"""Controlled local security attack scenarios package."""

from .bad_work import ensure_proxy_ranks_first
from .fake_reviews import review, run_review_scenario, submit_review
from .impersonation import run_impersonation


def run_scenario(state: dict, registry, name: str) -> dict:
    if name == "impersonation":
        return run_impersonation(state, registry)
    return run_review_scenario(state, registry, name)


__all__ = [
    "ensure_proxy_ranks_first",
    "review",
    "run_scenario",
    "submit_review",
]
