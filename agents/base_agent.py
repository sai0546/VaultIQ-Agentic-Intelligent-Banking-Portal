"""
agents/base_agent.py
====================
BaseAgent — shared scaffold for all SafeNest agents.

Every agent gets:
  • A planning phase  (emit a list of steps before acting)
  • A reflection phase (self-critique after getting results)
  • MCP access        (consult other agents mid-execution)
  • Structured output (always returns a dict with metadata)
"""

from __future__ import annotations
import time
from abc import ABC, abstractmethod
from typing import Any

from mcp.coordinator import MCPCoordinator
from mcp.messages    import AgentConsultRequest
from mcp.registry    import registry
from llm.groq_client import get_agent_llm
from utils.logger    import log_error


class BaseAgent(ABC):

    # Subclasses fill these in
    name:         str = "BaseAgent"
    description:  str = ""
    capabilities: list[str] = []

    def __init__(self):
        self._register()

    # ── Registry ─────────────────────────────────────────────
    def _register(self):
        registry.register(
            name         = self.name,
            handler      = self._handle_consult,
            description  = self.description,
            capabilities = self.capabilities,
        )

    def _handle_consult(self, query: str, customer_id: int | None = None,
                         context: dict | None = None) -> str:
        """Entry point used by MCP coordinator for consult requests."""
        result = self.run(query, customer_id or 0, MCPCoordinator())
        return result.get("output", str(result))

    # ── Core interface ────────────────────────────────────────
    def run(self, query: str, customer_id: int, mcp: MCPCoordinator) -> dict[str, Any]:
        start = time.time()
        try:
            # 1. Plan
            plan = self._plan(query, customer_id)
            mcp.log_plan(self.name, plan)

            # 2. Execute
            raw_output = self._execute(query, customer_id, mcp)

            # 3. Reflect
            reflection = self._reflect(query, raw_output)
            mcp.log_reflection(self.name, reflection)

            elapsed = round(time.time() - start, 2)
            return {
                "output":     raw_output,
                "plan":       plan,
                "reflection": reflection,
                "agent":      self.name,
                "elapsed_s":  elapsed,
            }
        except Exception as exc:
            log_error("system", str(exc), context=self.name)
            return {"output": f"Agent error: {exc}", "agent": self.name}

    # ── Planning ──────────────────────────────────────────────
    def _plan(self, query: str, customer_id: int) -> list[str]:
        """Override to return a list of planned steps. Default: generic plan."""
        return [
            f"Analyse query: '{query[:60]}'",
            "Retrieve relevant customer data",
            "Apply domain rules",
            "Synthesise response",
        ]

    # ── Execution (must implement) ────────────────────────────
    @abstractmethod
    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        ...

    # ── Reflection ────────────────────────────────────────────
    def _reflect(self, query: str, output: str) -> str:
        """Light-weight self-critique — no extra LLM call."""
        if not output or len(output) < 10:
            return "Output too short — may need more data."
        if "error" in output.lower():
            return "Output contains errors — customer should be escalated."
        return "Response looks complete and coherent."

    # ── MCP helpers ───────────────────────────────────────────
    def ask_agent(self, mcp: MCPCoordinator, target: str,
                  question: str, customer_id: int | None = None,
                  context: dict | None = None) -> str:
        """Consult another agent via the MCP coordinator."""
        req = AgentConsultRequest(
            requesting_agent = self.name,
            target_agent     = target,
            question         = question,
            context          = context or {},
            customer_id      = customer_id,
        )
        return mcp.consult(req)
