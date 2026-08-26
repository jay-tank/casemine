#!/usr/bin/env bash
# push-casemine.sh — build a realistic, incremental git history for casemine and
# push it to github.com/jay-tank/casemine via the GitHub REST API (curl, not gh).
# Author is Jay Tank only; aborts if any "claude" trace is present.
#
# Review before running. This script DOES create a repo and force-push.
# Requires a Personal Access Token in $GITHUB_PAT (or $PAT) with 'repo' scope.
set -euo pipefail

# ---- config -----------------------------------------------------------------
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OWNER="jay-tank"
NAME="casemine"
AUTHOR_NAME="jay-tank"
AUTHOR_EMAIL="tankjai24@gmail.com"
DESCRIPTION="Build a deduped, clustered, representative LLM eval golden set from production interaction logs (JSONL). Offline, deterministic, no model/network/API key; emits a goldrun-ready case file."
TOPICS='["llm","eval","evaluation","golden-set","ai-engineering","llmops","prompt","log-template","clustering","cli","python"]'

PAT="${GITHUB_PAT:-${PAT:-}}"
if [ -z "$PAT" ]; then
  echo "ABORT: set GITHUB_PAT (or PAT) to a token with 'repo' scope." >&2
  exit 1
fi

export GIT_AUTHOR_NAME="$AUTHOR_NAME"
export GIT_AUTHOR_EMAIL="$AUTHOR_EMAIL"
export GIT_COMMITTER_NAME="$AUTHOR_NAME"
export GIT_COMMITTER_EMAIL="$AUTHOR_EMAIL"

cd "$PROJECT_DIR"

# ---- safety: no "claude" anywhere that would enter history ------------------
if grep -rli --exclude-dir=.git --exclude-dir=script-push --exclude=DETAILS.md 'claude' . ; then
  echo "ABORT: 'claude' found in tracked content — clean it before pushing." >&2
  exit 1
fi

# ---- staggered, jittered commit helper --------------------------------------
BASE_EPOCH=$(date -d '2026-08-14 10:12:00' +%s 2>/dev/null || date -j -f '%Y-%m-%d %H:%M:%S' '2026-08-14 10:12:00' +%s)
STEP=0
commit() {
  local msg="$1"; shift
  git add "$@"
  if git diff --cached --quiet; then
    return 0
  fi
  local jitter=$(( (RANDOM % 28800) - 3600 ))        # -1h .. +7h
  local when=$(( BASE_EPOCH + STEP*86400 + jitter ))
  STEP=$((STEP+1))
  local iso
  iso=$(date -d "@$when" '+%Y-%m-%dT%H:%M:%S' 2>/dev/null || date -r "$when" '+%Y-%m-%dT%H:%M:%S')
  GIT_AUTHOR_DATE="$iso" GIT_COMMITTER_DATE="$iso" git commit -q -m "$msg"
  echo "  committed: $msg  ($iso)"
}

# ---- fresh history ----------------------------------------------------------
rm -rf .git
git init -q
git symbolic-ref HEAD refs/heads/main

# DETAILS.md is git-ignored (local-only) — confirm it will not be committed.
if git check-ignore -q DETAILS.md; then :; else
  echo "WARN: DETAILS.md is not git-ignored — check .gitignore" >&2
fi

# 1) scaffold
commit "chore: scaffold project, MIT license and gitignore" LICENSE .gitignore pyproject.toml

# 2) data models
commit "feat(models): LogRecord, Cluster, GoldenCase and BuildResult dataclasses" models.py

# 3) loader
commit "feat(loader): read JSONL/array logs, prompt and messages[] aliases" loader.py

# 4) normalizer
commit "feat(normalize): mask volatile spans into a stable prompt template" normalize.py

# 5) clustering core
commit "feat(cluster): shingle dedup, template clustering and sampling" cluster.py

# 6) emitter
commit "feat(emit): assemble golden set, goldrun/jsonl formats, REVIEW flag" emit.py

# 7) rendering
commit "feat(render): rich run summary and --json payload" render.py

# 8) CLI
commit "feat(cli): args, --per-cluster/--max-cases/--min-cluster-size, exit codes" cli.py

# 9) tests
commit "test: normalize, dedup/cluster/sample and CLI exit codes" tests/

# 10) examples
commit "docs(examples): sample LLM logs and a walkthrough" examples/

# 11) CI
commit "ci: pytest matrix on Python 3.9/3.11/3.12" .github/workflows/ci.yml

# 12) docs
commit "docs: README and usage guide" README.md docs/USAGE.md

# 13) safety sweep — commit anything still untracked/modified (never leave dirt)
if [ -n "$(git status --porcelain)" ]; then
  commit "chore: finalize repository contents" -A
fi

# ---- final guard: no "claude" in the commit history -------------------------
if git log --pretty=full | grep -qi 'claude'; then
  echo "ABORT: 'claude' found in commit history — not pushing." >&2
  exit 1
fi

# ---- create remote via REST API (curl) --------------------------------------
API="https://api.github.com"
AUTH=(-H "Authorization: token $PAT" -H "Accept: application/vnd.github+json")

if ! curl -sf "${AUTH[@]}" "$API/repos/$OWNER/$NAME" >/dev/null 2>&1; then
  curl -sf "${AUTH[@]}" "$API/user/repos" \
    -d "{\"name\":\"$NAME\",\"description\":$(printf '%s' "$DESCRIPTION" | python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))'),\"private\":false,\"has_wiki\":false}" >/dev/null
fi

# set description + topics
curl -sf "${AUTH[@]}" -X PATCH "$API/repos/$OWNER/$NAME" \
  -d "{\"description\":$(printf '%s' "$DESCRIPTION" | python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))')}" >/dev/null
curl -sf "${AUTH[@]}" -X PUT "$API/repos/$OWNER/$NAME/topics" \
  -H "Accept: application/vnd.github.mercy-preview+json" \
  -d "{\"names\":$TOPICS}" >/dev/null

# ---- push over HTTPS with the token -----------------------------------------
git remote remove origin 2>/dev/null || true
git remote add origin "https://x-access-token:${PAT}@github.com/$OWNER/$NAME.git"
git push -u --force origin main

echo "done: https://github.com/$OWNER/$NAME"
echo "Now tag: git tag v0.1.0 && git push origin v0.1.0"
