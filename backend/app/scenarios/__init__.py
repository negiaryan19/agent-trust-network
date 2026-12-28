"""Controlled local security attack scenarios package."""

from .bad_work import ensure_proxy_ranks_first
from .collusion import run_collusion
from .fake_reviews import review, run_review_scenario, submit_review
from .impersonation import run_impersonation
from .late_cheat import run_late_cheat


def run_scenario(state: dict, registry, name: str) -> dict:
    if name == "impersonation":
        return run_impersonation(state, registry)
    if name == "collusion":
        return run_collusion(state, registry)
    if name == "late-cheat":
        return run_late_cheat(state, registry)
    return run_review_scenario(state, registry, name)


__all__ = [
    "ensure_proxy_ranks_first",
    "review",
    "run_collusion",
    "run_late_cheat",
    "run_scenario",
    "submit_review",
]
