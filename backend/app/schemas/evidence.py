"""Strict Pydantic schemas for evidence reviews."""

from pydantic import Field

from .agents import Strict


class ReviewInput(Strict):
    task_id: str = Field(min_length=1, max_length=80)
    reviewer_id: str = Field(min_length=1, max_length=60)
    author_id: str = Field(min_length=1, max_length=60)
    artifact_id: str = Field(min_length=1, max_length=80)
    text: str = Field(default="Verified scheduling evidence.", min_length=1, max_length=240)
