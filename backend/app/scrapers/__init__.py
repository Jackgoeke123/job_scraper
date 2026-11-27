"""Scraper registry: maps each source to its fetcher and board tokens."""
from __future__ import annotations

from ..companies import ASHBY, GREENHOUSE, LEVER, SMARTRECRUITERS
from . import ashby, greenhouse, lever, remotive, remoteok, smartrecruiters

# (source name, fetch coroutine, list of board tokens)
REGISTRY = [
    ("greenhouse", greenhouse.fetch, GREENHOUSE),
    ("lever", lever.fetch, LEVER),
    ("ashby", ashby.fetch, ASHBY),
    ("smartrecruiters", smartrecruiters.fetch, SMARTRECRUITERS),
    ("remoteok", remoteok.fetch, [""]),
    ("remotive", remotive.fetch, [""]),
]

SOURCES = [name for name, _, _ in REGISTRY]


def tasks() -> list[tuple[str, str, object]]:
    """Flatten the registry into one (source, token, fetcher) job per board."""
    return [(name, token, fn) for name, fn, tokens in REGISTRY for token in tokens]
