"""Helpers for Next.js App Router pages.

These sites no longer ship `__NEXT_DATA__` / `__INITIAL_STATE__`; page data is
streamed as React Flight chunks inside `self.__next_f.push([1, "<json string>"])`
script calls. Concatenating the decoded strings yields text in which the
original JSON objects appear verbatim, so they can be pulled out with
`json.JSONDecoder.raw_decode`.
"""
from __future__ import annotations
import json
import re

_PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


def flight_text(html: str) -> str:
    """Decode and concatenate all Flight string chunks in a page."""
    parts: list[str] = []
    for m in _PUSH.finditer(html):
        try:
            parts.append(json.loads(m.group(1)))
        except json.JSONDecodeError:
            continue
    return "".join(parts)


def decode_after(text: str, key: str, start: int = 0) -> tuple[object, int] | tuple[None, int]:
    """Decode the JSON value that follows `"key":` (first match at/after start).

    Returns (value, end_index) or (None, -1) if not found / not decodable.
    """
    needle = f'"{key}":'
    idx = text.find(needle, start)
    while idx != -1:
        try:
            return json.JSONDecoder().raw_decode(text, idx + len(needle))
        except json.JSONDecodeError:
            idx = text.find(needle, idx + 1)
    return None, -1
