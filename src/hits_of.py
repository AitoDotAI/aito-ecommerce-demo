"""The rows of an Aito answer, or an AitoError when it has no `hits` list (silent-fallback audit, 22.12.2026).

A well-formed answer always has `hits`; `{"total": 0, "hits": []}` is "nothing found" and passes. An answer without the list is malformed,
and reading it as an empty list would show a failure as data: an empty catalogue, no sales, nothing to recommend, no prediction.
"""

from __future__ import annotations

from src.aito_client import AitoError


def hits_of(answer: object, what: str) -> list:
    hits = answer.get("hits") if isinstance(answer, dict) else None
    if not isinstance(hits, list):
        raise AitoError(f'{what}: the Aito answer has no hits list; not treating it as "nothing found": {str(answer)[:200]}')
    return hits
