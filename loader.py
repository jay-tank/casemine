"""Read LLM interaction logs (JSONL / NDJSON, or a JSON array of objects) into LogRecords.

Each log record is expected to describe one interaction:

    {"prompt": "…", "response": "…", "feature": "…", "rating": 5}

or, for chat-style logs:

    {"messages": [{"role": "user", "content": "…"}], "response": "…"}

`response` may also be nested chat-style; a handful of common field aliases are
accepted. Everything else on the record is retained as metadata.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from models import LogRecord


class LoaderError(Exception):
    """Raised for unreadable or malformed input (CLI turns this into exit 2)."""


# Field aliases seen across common logging setups.
_PROMPT_KEYS = ("prompt", "input", "question", "query", "user_prompt")
_RESPONSE_KEYS = ("response", "output", "completion", "answer", "assistant", "reply")
_MESSAGE_KEYS = ("messages", "conversation", "chat")
_META_DROP = set(_PROMPT_KEYS) | set(_RESPONSE_KEYS) | set(_MESSAGE_KEYS)


def _read_objects(path: str) -> List[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        raise LoaderError(f"cannot read '{path}': {exc}") from exc

    stripped = raw.lstrip()
    if not stripped:
        raise LoaderError(f"'{path}' is empty")

    # A single JSON array of objects is accepted too.
    if stripped[0] == "[":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise LoaderError(f"'{path}' is not valid JSON: {exc}") from exc
        if not isinstance(data, list):
            raise LoaderError(f"'{path}' must be a JSON array of objects")
        return [_require_object(o, path, i + 1) for i, o in enumerate(data)]

    # Otherwise JSONL / NDJSON — one object per non-blank line.
    objs: List[Dict[str, Any]] = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LoaderError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        objs.append(_require_object(obj, path, lineno))
    if not objs:
        raise LoaderError(f"'{path}' contains no records")
    return objs


def _require_object(obj: Any, path: str, lineno: int) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise LoaderError(f"{path}:{lineno}: each record must be a JSON object")
    return obj


def _first(obj: Dict[str, Any], keys: Tuple[str, ...]) -> Any:
    for k in keys:
        if k in obj and obj[k] is not None:
            return obj[k]
    return None


def _text_from_messages(messages: Any) -> str:
    """Join the user turns of a chat log into a single prompt string."""
    if not isinstance(messages, list):
        return ""
    user_parts: List[str] = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role", "")).lower()
        content = m.get("content", "")
        if isinstance(content, list):  # content-block style
            content = " ".join(
                str(b.get("text", "")) for b in content if isinstance(b, dict)
            )
        if role in ("user", "human", ""):
            if str(content).strip():
                user_parts.append(str(content).strip())
    if user_parts:
        return "\n".join(user_parts)
    # No explicit user turn — fall back to the last message with content.
    for m in reversed(messages):
        if isinstance(m, dict) and str(m.get("content", "")).strip():
            return str(m["content"]).strip()
    return ""


def _response_text(value: Any) -> str:
    if isinstance(value, dict):  # e.g. {"role": "assistant", "content": "…"}
        content = value.get("content", "")
        if isinstance(content, list):
            content = " ".join(
                str(b.get("text", "")) for b in content if isinstance(b, dict)
            )
        return str(content).strip()
    if isinstance(value, list):
        return _text_from_messages(value)
    return "" if value is None else str(value).strip()


def load(path: str) -> List[LogRecord]:
    """Load logs from `path`. Records with no usable prompt are skipped."""
    objs = _read_objects(path)
    records: List[LogRecord] = []
    for i, obj in enumerate(objs):
        prompt = _first(obj, _PROMPT_KEYS)
        if prompt is None:
            prompt = _text_from_messages(_first(obj, _MESSAGE_KEYS))
        prompt = "" if prompt is None else str(prompt).strip()
        if not prompt:
            continue  # unusable record — nothing to build a case from
        response = _response_text(_first(obj, _RESPONSE_KEYS))
        meta = {k: v for k, v in obj.items() if k not in _META_DROP}
        records.append(LogRecord(index=i, prompt=prompt, response=response, meta=meta))
    return records
