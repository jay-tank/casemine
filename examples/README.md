# Examples

`logs.jsonl` is a small sample of production-style LLM logs: three recurring
prompt shapes (order summaries, refund emails, translations), one exact
duplicate, one chat-style `messages[]` record, and a one-off "capital of France"
question that is *not* representative of anything.

Build a golden set from it:

```bash
# One representative case per recurring template -> goldrun-ready JSONL
casemine examples/logs.jsonl

# Two per cluster, richer output with provenance fields
casemine examples/logs.jsonl --per-cluster 2 --format jsonl

# Write the golden set to a file (summary still prints to stderr)
casemine examples/logs.jsonl -o goldenset.jsonl

# Inspect the whole run as one JSON document
casemine examples/logs.jsonl --json
```

What to expect: the exact duplicate is removed, the three recurring templates
each become a cluster, the one-off question is dropped (below
`--min-cluster-size`), and every emitted case carries `"review": "REVIEW"` —
because its `expected` is only *seeded* from the logged response and must be
checked by a human before it is trusted as ground truth.

Then run the set against a model with [goldrun](https://github.com/jay-tank/goldrun):

```bash
casemine examples/logs.jsonl -o goldenset.jsonl
goldrun goldenset.jsonl        # casemine builds it, goldrun runs it
```
