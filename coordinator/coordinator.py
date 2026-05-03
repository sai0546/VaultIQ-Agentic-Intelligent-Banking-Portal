"""
coordinator/coordinator.py
===========================
MCP-aware router.  Creates a fresh MCPCoordinator per request, routes the
intent to the right agent, and returns the full MCP trace alongside the result.
"""

from __future__ import annotations
import sys, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from agents import loan_agent, transaction_agent, fraud_agent, support_agent, compliance_agent
from auth.auth      import enforce_access
from mcp.coordinator import MCPCoordinator


AGENT_MAP = {
    "loan_check":        ("Loan Eligibility Agent",   lambda q, cid, mcp: loan_agent._agent.run(q, cid, mcp)),
    "transaction_issue": ("Transaction Agent",         lambda q, cid, mcp: transaction_agent._agent.run(q, cid, mcp)),
    "fraud_check":       ("Fraud Detection Agent",     lambda q, cid, mcp: fraud_agent._agent.run(q, cid, mcp)),
    "compliance_check":  ("Compliance Agent",          lambda q, cid, mcp: compliance_agent._agent.run(q, cid, mcp)),
    "general_query":     ("Support Agent",             lambda q, cid, mcp: support_agent._agent.run(q, cid, mcp)),
}


def route(intent: str, query: str, customer_id: int, logged_in_user: dict) -> dict:
    """
    Route query → agent via MCP coordinator.

    Returns dict with:
      agent, intent, raw_result, access_denied, mcp_trace,
      plan, reflection, elapsed_s
    """
    intent = intent.strip().lower()
    if intent not in AGENT_MAP:
        intent = "general_query"

    # ── Access control ─────────────────────────────────────────
    if intent != "general_query":
        allowed, denial_msg = enforce_access(logged_in_user, customer_id)
        if not allowed:
            return {
                "agent":         "Authorization Guard",
                "intent":        intent,
                "raw_result":    denial_msg,
                "access_denied": True,
                "mcp_trace":     [],
                "plan":          [],
                "reflection":    "",
                "elapsed_s":     0,
            }

    agent_name, agent_fn = AGENT_MAP[intent]

    # ── Create per-request MCP coordinator ─────────────────────
    mcp = MCPCoordinator()
    mcp.broadcast("coordinator", f"Routing intent='{intent}' to {agent_name}")

    try:
        agent_result = agent_fn(query, customer_id, mcp)

        # agent_result is a dict from BaseAgent.run()
        raw_output  = agent_result.get("output", str(agent_result))
        plan        = agent_result.get("plan", [])
        reflection  = agent_result.get("reflection", "")
        elapsed_s   = agent_result.get("elapsed_s", 0)

    except Exception as e:
        raw_output = f"Agent error: {e}"
        plan       = []
        reflection = ""
        elapsed_s  = 0

    mcp.broadcast("coordinator", f"{agent_name} completed in {elapsed_s}s")

    return {
        "agent":         agent_name,
        "intent":        intent,
        "raw_result":    raw_output,
        "access_denied": False,
        "mcp_trace":     mcp.get_trace(),
        "plan":          plan,
        "reflection":    reflection,
        "elapsed_s":     elapsed_s,
    }
