"""Strict Pydantic schema enforced on optional LLM extraction responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LLMIntentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_text: str = Field(min_length=1, max_length=140)
    seats: int | None = Field(default=None, ge=1, le=500, strict=True)
    allowed: list[Literal["09:00", "10:00", "11:00"]] | None = Field(
        default=None, max_length=3
    )
    day: str = Field(default="Monday", max_length=32)
    explanation: str = Field(default="", max_length=240)
