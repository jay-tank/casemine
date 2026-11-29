# casemine

**Mine a representative LLM eval golden set out of the logs you already have — instead of hand-writing cases from memory.**

<!-- HASHNODE_ARTICLE_URL -->

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Every team that ships an LLM feature is told to "build an eval set." So someone
sits down and hand-writes twenty cases from memory — and that set is both slow to
produce and quietly unrepresentative: it over-covers the clever edge cases you
happened to think of and under-covers the boring prompt that actually accounts
for 60% of production traffic. Meanwhile your logs already contain thousands of
real prompts your users actually send.

`casemine` turns those logs into a golden set. It reads your LLM interaction logs
(JSONL), figures out the handful of distinct *shapes* of prompt hiding in the
noise, and emits a small, deduped, representative set of cases — one (or `N`) per
shape — ready to feed an eval runner.

```text
$ casemine production-logs.jsonl --per-cluster 1

 stage                    ┃ value
━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━
 logs in                  │  4120
 duplicates removed       │  1837
 dedup ratio              │ 44.6%
 clusters found           │    38
 clusters kept (>= 2)     │    21
 cases emitted            │    21

templates represented:
  Summarize order <ID> placed on <TS> for <NUM> (1 case(s))
  Draft a refund email for customer <EMAIL> regarding ticket <ID> (1 case(s))
  Translate '<...>' into French for user <ID> (1 case(s))
  ...

Every `expected` is seeded from a logged response and flagged REVIEW —
verify before using as ground truth.
```

The golden set itself is written to stdout (or `-o file`) as JSONL:

```json
{"id": "case-0001", "prompt": "Summarize order ORD-8842 placed on 2026-08-01 for $42.50", "expected": "Order ORD-8842 for $42.50 was placed on Aug 1, 2026.", "assertions": [], "review": "REVIEW"}
```

It is **offline and deterministic** — no model, no network, no API key, and the
only dependency is `rich`. Same logs in, same golden set out.

## How it works

The pipeline is five deterministic stages:

1. **Normalize.** Each prompt is masked into a *template* — a log-template
   extractor for prompts. Volatile spans (numbers, UUIDs, emails, timestamps,
   URLs, long ids/hashes) become placeholders like `<NUM>`, `<ID>`, `<TS>`, so
   two prompts that differ only in their values collapse to one template.
2. **Dedup.** Exact and near-duplicate prompts (word-shingle Jaccard within a
   template) are collapsed, and the surviving record remembers how many
   duplicates it absorbed (its frequency).
3. **Cluster.** Records are grouped by template. Clusters with fewer than
   `--min-cluster-size` occurrences are dropped as too rare to be worth an eval
   case.
4. **Sample.** Up to `--per-cluster N` representatives are taken from each
   cluster — the most frequent / most central first — capped at `--max-cases M`
   total, chosen round-robin so a small cluster is never starved by a big one.
5. **Emit.** Each representative becomes a case `{id, prompt, expected,
   assertions, review}`: the **original** prompt verbatim, the `expected` seeded
   from that log's response and flagged `REVIEW`, and an empty `assertions` list
   for you to fill in.

## Install

```bash
pip install casemine
```

## Usage

```bash
casemine logs.jsonl                              # 1 case per template -> stdout
casemine logs.jsonl -o goldenset.jsonl           # write the set to a file
casemine logs.jsonl --per-cluster 3              # up to 3 representatives each
casemine logs.jsonl --max-cases 50               # cap the total set size
casemine logs.jsonl --min-cluster-size 5         # ignore rare prompt shapes
casemine logs.jsonl --format jsonl               # add template/frequency provenance
casemine logs.jsonl --json                       # summary + cases as one document
casemine logs.jsonl --no-color                   # no ANSI
```

### Input shape

One JSON object per line (JSONL/NDJSON), or a JSON array of objects. Each record
should carry a prompt and, ideally, the response that was logged for it:

```json
{"prompt": "…", "response": "…", "feature": "summary", "rating": 5}
{"messages": [{"role": "user", "content": "…"}], "response": "…"}
```

Common field aliases are accepted (`input`/`question`/`query` for the prompt,
`output`/`completion`/`answer` for the response). Chat logs with `messages[]` use
the user turns as the prompt. Any other keys (`feature`, `user`, `rating`,
`feedback`, …) are kept as metadata. Records with no usable prompt are skipped.

### Output formats

- `--format goldrun` (default) — the minimal runner schema
  `{id, prompt, expected, assertions, review}`, ready to hand straight to
  [goldrun](https://github.com/jay-tank/goldrun).
- `--format jsonl` — the same, plus provenance (`template`, `cluster_size`,
  `frequency`) for triage and analysis.

## Exit codes

- `0` — a golden set was built (one or more cases emitted).
- `1` — zero usable cases (no cluster met `--min-cluster-size`).
- `2` — usage error (bad arguments, or unreadable/malformed input).

## casemine builds the set · goldrun runs it

[goldrun](https://github.com/jay-tank/goldrun) does the opposite job: it *runs* an
existing golden set against a model on every change and fails CI when a case
regresses. It assumes you already have the set — which is exactly the slow,
manual part. `casemine` produces that set from real traffic, so the two are
complementary:

```bash
casemine production-logs.jsonl -o goldenset.jsonl   # casemine: BUILD from logs
goldrun goldenset.jsonl --baseline main.json        # goldrun: RUN in CI
```

Curate the emitted `expected` values and add `assertions`, and the file drops
straight into goldrun.

## Honest limitations

- **Clustering is template/shingle-based, not semantic.** Two prompts that mean
  the same thing but are worded differently land in different clusters. casemine
  groups by *structure*, not by meaning — there are no embeddings here, by
  design (it keeps the tool offline and deterministic).
- **`expected` MUST be human-reviewed.** It is *seeded* from whatever the model
  happened to say in the log — which may have been wrong. That is why every case
  is flagged `REVIEW`. Never treat a seeded `expected` as ground truth
  unverified.
- **Sampling is a heuristic.** "Representative" means most-frequent / most-central
  within a template cluster, not a guaranteed statistical sample. It is a strong
  starting point, not a substitute for a domain expert's judgement on coverage.
- **Masking is regex-based.** The normalizer catches common volatile spans
  (numbers, UUIDs, emails, timestamps, long ids); an unusual identifier format
  may slip through and split a cluster, or an over-broad match may over-collapse.

## License

MIT © Jay Tank
