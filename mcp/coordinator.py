"""
mcp/coordinator.py
==================
MCP Coordinator — routes inter-agent messages, maintains a full message trace
for the current request, and exposes the trace to the admin dashboard.

Flow:
  1. Agent A sends a ConsultRequest to the MCP coordinator.
  2. Coordinator looks up the target agent in the registry.
  3. Target agent handler is invoked synchronously.
  4. Response is returned to Agent A and logged.
  5. Full trace is accessible via MCPCoordinator.get_trace().
"""

from __future__ import annotations

import threading
from typing import Any

from mcp.messages import (
    MCPMessage, MCPMessageType,
    AgentConsultRequest, AgentConsultResponse,
)
from mcp.registry import registry


class MCPCoordinator:
    """Thread-local message coordinator for a single query lifecycle."""

    def __init__(self):
        self._trace:   list[dict]  = []
        self._lock:    threading.Lock = threading.Lock()
        self._active:  bool = True

    # ── Core routing ────────────────────────────────────────────
    def consult(self, request: AgentConsultRequest) -> str:
        """
        Route a ConsultRequest to the target agent.
        Returns the agent's answer string.
        """
        if not self._active:
            return "[MCP] coordinator shut down"

        msg = request.to_mcp_message()
        self._log(msg)

        handler = registry.get(request.target_agent)
        if handler is None:
            err_msg = f"[MCP] Agent '{request.target_agent}' not registered."
            self._log_error(request.requesting_agent, request.target_agent, err_msg)
            return err_msg

        try:
            answer = handler(
                query       = request.question,
                customer_id = request.customer_id,
                context     = request.context,
            )
            response = AgentConsultResponse(
                responding_agent = request.target_agent,
                requesting_agent = request.requesting_agent,
                answer           = str(answer),
                confidence       = 0.9,
            )
            resp_msg = response.to_mcp_message()
            self._log(resp_msg)
            return answer

        except Exception as exc:
            err = f"[MCP] Error from {request.target_agent}: {exc}"
            self._log_error(request.requesting_agent, request.target_agent, err)
            return err

    def broadcast(self, sender: str, message: str, payload: dict | None = None):
        """Broadcast a status message to the trace (no routing)."""
        msg = MCPMessage(
            msg_type = MCPMessageType.BROADCAST,
            sender   = sender,
            receiver = "ALL",
            payload  = {"message": message, **(payload or {})},
        )
        self._log(msg)

    def log_plan(self, agent: str, plan: list[str]):
        """Record the agent's execution plan."""
        msg = MCPMessage(
            msg_type = MCPMessageType.PLAN,
            sender   = agent,
            receiver = "MCP",
            payload  = {"steps": plan},
        )
        self._log(msg)

    def log_reflection(self, agent: str, reflection: str):
        """Record a reflection step."""
        msg = MCPMessage(
            msg_type = MCPMessageType.REFLECT,
            sender   = agent,
            receiver = "MCP",
            payload  = {"reflection": reflection},
        )
        self._log(msg)

    # ── Trace access ─────────────────────────────────────────────
    def get_trace(self) -> list[dict]:
        with self._lock:
            return list(self._trace)

    def shutdown(self):
        self._active = False

    # ── Internal ─────────────────────────────────────────────────
    def _log(self, msg: MCPMessage):
        with self._lock:
            self._trace.append(msg.to_dict())

    def _log_error(self, sender: str, receiver: str, error: str):
        msg = MCPMessage(
            msg_type = MCPMessageType.ERROR,
            sender   = sender,
            receiver = receiver,
            payload  = {"error": error},
        )
        self._log(msg)
