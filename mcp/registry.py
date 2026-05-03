"""
mcp/registry.py
===============
Global agent registry.  Agents register themselves at startup so the MCP
coordinator can route inter-agent consult requests to the right handler.
"""

from __future__ import annotations
from typing import Callable, Any


class AgentRegistry:
    _instance: "AgentRegistry | None" = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._agents: dict[str, Callable] = {}
            cls._instance._meta:   dict[str, dict]     = {}
        return cls._instance

    def register(self, name: str, handler: Callable, description: str = "", capabilities: list[str] | None = None):
        self._agents[name] = handler
        self._meta[name]   = {
            "description":  description,
            "capabilities": capabilities or [],
        }

    def get(self, name: str) -> Callable | None:
        return self._agents.get(name)

    def list_agents(self) -> list[dict]:
        return [
            {"name": n, **self._meta[n]}
            for n in self._agents
        ]

    def is_registered(self, name: str) -> bool:
        return name in self._agents

    def clear(self):
        self._agents.clear()
        self._meta.clear()


# Module-level singleton
registry = AgentRegistry()
