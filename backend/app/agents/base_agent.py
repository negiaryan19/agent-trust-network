"""Minimal shared base contract for locally registered Relay agents."""

from abc import ABC, abstractmethod


class BaseAgent(ABC):
    handler_name: str
    capability: str

    @abstractmethod
    def run(self, payload: dict) -> dict:
        """Execute the agent's capability on a validated input payload."""
