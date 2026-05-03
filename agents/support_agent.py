"""
agents/support_agent.py — Advanced Support Agent
==================================================
Semantic ticket search via FAISS + MCP consultation of specialist agents
when the support ticket match is weak.  Falls back to human escalation.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate

from agents.base_agent            import BaseAgent
from agents.tools.support_tools   import SUPPORT_TOOLS
from llm.groq_client              import get_agent_llm
from mcp.coordinator              import MCPCoordinator


PROMPT_TEMPLATE = """You are a Customer Support Specialist at SafeNest Bank.
You use past support cases and expert knowledge to resolve customer queries quickly and empathetically.

Available tools:
{tools}

MANDATORY REASONING FORMAT:
Question: {input}
Thought: Understand what kind of support is needed and which past cases are relevant
Action: one of [{tool_names}]
Action Input: the exact input for the tool
Observation: the tool result
... (repeat as needed)
Thought: I have the best resolution
Final Answer: A warm, clear, actionable response that resolves the customer's issue

RESOLUTION PROTOCOL:
1. Search past tickets for similar issues (search_support_tickets)
2. If similarity score > 0.6 → use that resolution with personalisation
3. If similarity score 0.3–0.6 → combine ticket insight with specialist context: {specialist_context}
4. If similarity score < 0.3 → escalate to human agent (escalate_to_human)
5. Always check support categories for context (get_all_support_categories)

TONE: Empathetic, professional, solution-focused. Use "you" and "your".

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


class SupportAgent(BaseAgent):
    name         = "Support Agent"
    description  = "Resolves customer support queries using semantic search over past cases and specialist consultation"
    capabilities = ["general_query", "ticket_search", "escalation", "customer_support"]

    def _plan(self, query: str, customer_id: int) -> list[str]:
        return [
            f"Search past support tickets semantically for: '{query[:50]}'",
            "Assess similarity score of best match",
            "If weak match: consult specialist agents via MCP",
            "Compose personalised resolution from best available source",
            "Escalate to human agent if confidence too low",
        ]

    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        # MCP: optionally consult a specialist depending on query keywords
        specialist_context = "No additional specialist context."
        if mcp and customer_id:
            query_lower = query.lower()
            if any(w in query_lower for w in ["loan", "emi", "credit", "borrow"]):
                ans = self.ask_agent(mcp, "Loan Eligibility Agent", query, customer_id)
                if ans and "[MCP]" not in ans:
                    specialist_context = f"Loan specialist: {ans[:200]}"
            elif any(w in query_lower for w in ["fraud", "suspicious", "unauthorised", "hack"]):
                ans = self.ask_agent(mcp, "Fraud Detection Agent", query, customer_id)
                if ans and "[MCP]" not in ans:
                    specialist_context = f"Fraud specialist: {ans[:200]}"
            elif any(w in query_lower for w in ["block", "decline", "fail", "transfer", "limit"]):
                ans = self.ask_agent(mcp, "Transaction Agent", query, customer_id)
                if ans and "[MCP]" not in ans:
                    specialist_context = f"Transaction specialist: {ans[:200]}"

        prompt = PromptTemplate(
            template        = PROMPT_TEMPLATE,
            input_variables = ["input", "agent_scratchpad"],
            partial_variables={
                "tools":              "\n".join(f"{t.name}: {t.description}" for t in SUPPORT_TOOLS),
                "tool_names":         ", ".join(t.name for t in SUPPORT_TOOLS),
                "specialist_context": specialist_context,
            },
        )
        agent    = create_react_agent(llm=get_agent_llm(), tools=SUPPORT_TOOLS, prompt=prompt)
        executor = AgentExecutor(
            agent=agent, tools=SUPPORT_TOOLS,
            verbose=False, max_iterations=10,
            handle_parsing_errors=True,
        )
        result = executor.invoke({"input": f"Question: {query}"})
        return result["output"]

    def _reflect(self, query: str, output: str) -> str:
        if "TKT-" in output or "escalat" in output.lower():
            return "Escalation ticket generated — customer will be contacted."
        if len(output) > 50:
            return "Resolution provided with adequate detail — complete."
        return "Response may be too brief — consider more detail."


_agent = SupportAgent()

def resolve_query(query: str, customer_id: int = 0) -> str:
    try:
        result = _agent.run(query, customer_id, MCPCoordinator())
        return result.get("output", "Unable to find a resolution.")
    except Exception as e:
        return f"Error searching support tickets: {e}"
