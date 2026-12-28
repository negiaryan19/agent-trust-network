"""Strict Pydantic schemas for tasks, NL parsing, and human decisions."""

from typing import Literal

from pydantic import Field, field_validator

from .agents import Strict


class Job(Strict):
    text: str = Field(min_length=1, max_length=400)
    seats: int = Field(ge=1, le=500, strict=True)
    allowed: list[Literal["09:00", "10:00", "11:00"]] = Field(
        min_length=1, max_length=3
    )
    manual: bool = False

    @field_validator("allowed")
    @classmethod
    def unique(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Duplicate slot")
        return sorted(value)


class NaturalJob(Strict):
    request: str = Field(min_length=3, max_length=400)
    seats: int | None = Field(default=None, ge=1, le=500, strict=True)
    allowed: list[Literal["09:00", "10:00", "11:00"]] | None = Field(
        default=None, min_length=1, max_length=3
    )
    manual: bool = False

    @field_validator("allowed")
    @classmethod
    def unique(cls, value):
        return Job.unique(value) if value is not None else None


class ParseInput(Strict):
    text: str = Field(min_length=1, max_length=400)
    fallback_seats: int = Field(default=30, ge=1, le=500, strict=True)
    fallback_allowed: list[Literal["09:00", "10:00", "11:00"]] | None = Field(
        default=None, min_length=1, max_length=3
    )

    @field_validator("fallback_allowed")
    @classmethod
    def unique(cls, value):
        return Job.unique(value) if value is not None else None


class Decision(Strict):
    action: Literal["approve", "reject", "stop"]
    reason: str = Field(default="", max_length=180)


class RejectBody(Strict):
    reason: str = Field(min_length=1, max_length=180)


class OptionalReason(Strict):
    reason: str = Field(default="", max_length=180)
