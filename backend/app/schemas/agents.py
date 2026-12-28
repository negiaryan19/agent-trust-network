"""Strict Pydantic schemas for agents, registration, and discovery."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..core.policy import MIN_SCORE


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Worker(Strict):
    name: str = Field(min_length=2, max_length=35, pattern=r"^[a-zA-Z0-9 -]+$")
    owner: str = Field(min_length=2, max_length=35, pattern=r"^[a-zA-Z0-9 -]+$")
    capability: Literal["schedule", "interpret", "verify", "review"] = "schedule"
    description: str | None = Field(default=None, max_length=180)


class ChallengeInput(Strict):
    id: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=35, pattern=r"^[a-zA-Z0-9 -]+$")
    owner: str = Field(min_length=2, max_length=35, pattern=r"^[a-zA-Z0-9 -]+$")
    public_key: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-fA-F]+$")
    capability: Literal["schedule", "interpret", "verify", "review"] = "schedule"
    description: str | None = Field(default=None, max_length=180)
    endpoint_url: str | None = Field(default=None, max_length=256)


class EnrolInput(Strict):
    proof: dict
    signature: str = Field(min_length=1, max_length=200)
    approve_owner: bool = True


class Status(Strict):
    blocked: bool


class DiscoveryQuery(Strict):
    required_capability: Literal["interpret", "schedule", "verify", "review"]
    minimum_reputation: int = Field(default=MIN_SCORE, ge=0, le=100, strict=True)
    required_permission: str | None = Field(default=None, max_length=60)
    task_id: str | None = Field(default=None, max_length=80)
    exclude_ids: list[str] = Field(default_factory=list, max_length=30)
    allow_proxy: bool = False
