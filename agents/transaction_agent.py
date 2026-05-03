"""
agents/transaction_agent.py — Advanced Transaction Agent
=========================================================
Explains blocked/failed transactions with customer-friendly language.
Consults the Compliance Agent to check if a block was rule-driven.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate

from agents.base_agent              import BaseAgent
from agents.tools.transaction_tools import TRANSACTION_TOOLS
from llm.groq_client                import get_agent_llm
from mcp.coordinator                import MCPCoordinator


PROMPT_TEMPLATE = """You are a Transaction Specialist at SafeNest Bank.
You help customers understand why transactions were blocked, declined, or flagged.

Available tools:
{tools}

MANDATORY REASONING FORMAT:
Question: {input}
Thought: Determine which transactions to look up and why
Action: one of [{tool_names}]
Action Input: the exact input for the tool
Observation: the tool result
... (repeat as needed)
Thought: I have the full transaction picture
Final Answer: A clear, empathetic explanation of what happened and what the customer can do next

APPROACH:
1. Get all blocked/flagged transactions first (get_blocked_transactions)
2. If a specific transaction is mentioned, look it up (lookup_transaction)
3. Translate technical codes to plain language (explain_block_reason)
4. Always provide actionable next steps

COMPLIANCE CONTEXT: {compliance_context}

Customer-friendly tone: be empathetic, clear, and solution-focused.

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


class TransactionAgent(BaseAgent):
    name         = "Transaction Agent"
    description  = "Explains blocked, declined or failed transactions and provides resolution steps"
    capabilities = ["transaction_issue", "block_explanation", "transaction_lookup"]

    def _plan(self, query: str, customer_id: int) -> list[str]:
        return [
            f"Retrieve all blocked/flagged transactions for customer {customer_id}",
            "Identify the most recent or most relevant issue",
            "Consult Compliance Agent to confirm if block was rule-driven",
            "Translate technical reason codes to plain language",
            "Provide actionable resolution steps",
        ]

    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        compliance_context = "Check daily limits and fraud thresholds."
        if mcp:
            comp_raw = self.ask_agent(
                mcp, "Compliance Agent",
                f"What banking rules would cause a transaction block for customer {customer_id}? "
                "Summarise daily limits and fraud thresholds in one sentence.",
                customer_id = customer_id,
            )
            if comp_raw and "[MCP]" not in comp_raw:
                compliance_context = comp_raw[:250]

        prompt = PromptTemplate(
            template        = PROMPT_TEMPLATE,
            input_variables = ["input", "agent_scratchpad"],
            partial_variables={
                "tools":              "\n".join(f"{t.name}: {t.description}" for t in TRANSACTION_TOOLS),
                "tool_names":         ", ".join(t.name for t in TRANSACTION_TOOLS),
                "compliance_context": compliance_context,
            },
        )
        agent    = create_react_agent(llm=get_agent_llm(), tools=TRANSACTION_TOOLS, prompt=prompt)
        executor = AgentExecutor(
            agent=agent, tools=TRANSACTION_TOOLS,
            verbose=False, max_iterations=10,
            handle_parsing_errors=True,
        )
        result = executor.invoke({"input": f"Customer ID: {customer_id}\nQuestion: {query}"})
        return result["output"]

    def _reflect(self, query: str, output: str) -> str:
        action_words = ["can", "please", "contact", "try", "visit", "reset", "request", "retry"]
        if any(w in output.lower() for w in action_words):
            return "Response includes actionable next steps — complete."
        return "Response may be missing actionable guidance for the customer."


_agent = TransactionAgent()

def explain_transaction(customer_id: int, query: str = "Why was my transaction blocked?") -> str:
    try:
        result = _agent.run(query, customer_id, MCPCoordinator())
        return result.get("output", "Unable to retrieve transaction information.")
    except Exception as e:
        return f"Error looking up transaction: {e}"
