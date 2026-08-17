"""Turn a raw prompt into a stable template by masking volatile spans.

This is a log-template extractor for prompts: structurally-identical prompts that
differ only in ids, numbers, emails or timestamps collapse to the same template,
so they can be clustered together. The masking is deterministic and offline — a
fixed set of regexes applied in a fixed order (most specific first).
"""

from __future__ import annotations

import re

# Order matters: specific patterns (timestamps, emails, uuids) run before the
# greedy number/id patterns so the latter don't eat their pieces.
_PATTERNS = [
    # ISO-ish timestamps and dates: 2026-08-17T12:36:00Z, 2026/08/17 12:36
    (re.compile(r"\b\d{4}[-/]\d{2}[-/]\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?Z?)?\b"), "<TS>"),
    # Clock times on their own: 12:36:05
    (re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b"), "<TS>"),
    # Emails
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "<EMAIL>"),
    # URLs
    (re.compile(r"\bhttps?://[^\s]+"), "<URL>"),
    # UUIDs
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    # Long hex blobs (>=16 hex chars): commit shas, hashes
    (re.compile(r"\b[0-9a-fA-F]{16,}\b"), "<HEX>"),
    # Long mixed alphanumeric ids (>=8 chars, contains at least one digit):
    # order ids, api-ish tokens, sku codes like ORD-8842A1, user_4f9c2b
    (re.compile(r"\b(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{8,}\b"), "<ID>"),
    # Any remaining number (int/decimal, optional sign, thousands separators, %/$)
    (re.compile(r"[-+]?\$?\d[\d,]*(?:\.\d+)?%?"), "<NUM>"),
]

_WS = re.compile(r"\s+")


def normalize(prompt: str) -> str:
    """Return the masked template for `prompt` (whitespace-collapsed, trimmed)."""
    text = prompt
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return _WS.sub(" ", text).strip()
