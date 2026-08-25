# casemine usage

`casemine` builds an LLM eval golden set from production interaction logs. It is
offline and deterministic — no model, no network, no API key.

## Synopsis

```bash
casemine LOGS [options]
```

`LOGS` is a JSONL/NDJSON file (one JSON object per line) or a JSON array of
objects. Each object describes one logged LLM interaction.

## Input records

| Field | Meaning |
| :--- | :--- |
| `prompt` | The user prompt (aliases: `input`, `question`, `query`, `user_prompt`). |
| `messages` | Chat-style turns; the user turns are used as the prompt (aliases: `conversation`, `chat`). |
| `response` | The logged model response (aliases: `output`, `completion`, `answer`, `reply`). Seeds `expected`. |
| *anything else* | Retained as metadata (`feature`, `user`, `rating`, `feedback`, …). |

A record with no usable prompt (neither `prompt` nor a user turn in `messages`)
is skipped.

## Options

| Flag | Meaning |
| :--- | :--- |
| `-o, --output PATH` | Write the golden set here (default: stdout). The summary always goes to stderr. |
| `--per-cluster N` | Representative cases to emit per cluster. Default `1`. |
| `--max-cases M` | Cap on total cases emitted. Default `100`. |
| `--min-cluster-size K` | Drop clusters with fewer than `K` occurrences. Default `2`. |
| `--format {goldrun,jsonl}` | Golden-set schema. `goldrun` = minimal runner shape; `jsonl` = + provenance. Default `goldrun`. |
| `--json` | Emit summary + cases as one JSON document. |
| `--no-color` | Disable ANSI color. |
| `--version` | Print version and exit. |

## Pipeline

1. **Normalize** — mask volatile spans (numbers, UUIDs, emails, timestamps,
   URLs, long ids/hashes) into placeholders to get a stable prompt *template*.
2. **Dedup** — collapse exact and near-duplicate prompts (word-shingle Jaccard
   within a template); the survivor records how many duplicates it absorbed.
3. **Cluster** — group by template; drop clusters below `--min-cluster-size`.
4. **Sample** — take up to `--per-cluster` representatives per cluster
   (most-frequent / most-central), capped at `--max-cases`, round-robin.
5. **Emit** — one case per representative: `{id, prompt, expected, assertions,
   review}`.

## Output schema

Each emitted case (JSONL, one per line):

```json
{"id": "case-0001", "prompt": "<original prompt>", "expected": "<seeded from the logged response>", "assertions": [], "review": "REVIEW"}
```

With `--format jsonl`, each case also carries `template`, `cluster_size` and
`frequency`.

The `review` field is always `"REVIEW"`: `expected` is only *seeded* from the
logged response and must be verified by a human before use as ground truth.

## Exit codes

- `0` — a golden set was built (one or more cases emitted).
- `1` — zero usable cases (no cluster met `--min-cluster-size`).
- `2` — usage error (bad arguments, or unreadable/malformed input).

## Feeding goldrun

`casemine` builds a set; [goldrun](https://github.com/jay-tank/goldrun) runs it:

```bash
casemine production-logs.jsonl -o goldenset.jsonl
goldrun goldenset.jsonl
```

Review the seeded `expected` values and add `assertions` before relying on the
set as a regression bar.
