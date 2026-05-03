"""
agents/fraud_agent.py — Advanced Fraud Detection Agent
========================================================
Multi-step fraud analysis with MCP consultation of the Transaction Agent
for recent activity context before issuing a security assessment.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate

from agents.base_agent        import BaseAgent
from agents.tools.fraud_tools import FRAUD_TOOLS
from llm.groq_client          import get_agent_llm
from mcp.coordinator          import MCPCoordinator


PROMPT_TEMPLATE = """You are a Senior Fraud Detection Specialist at SafeNest Bank.
You use pattern analysis, anomaly detection, and transaction history to identify suspicious activity.

Available tools:
{tools}

MANDATORY REASONING FORMAT:
Question: {input}
Thought: Plan my fraud investigation approach
Action: one of [{tool_names}]
Action Input: the exact input for the tool
Observation: the tool result
... (repeat until investigation is complete)
Thought: I now have a comprehensive fraud assessment
Final Answer: A clear security report with risk level (LOW/MEDIUM/HIGH), findings, and recommended actions

INVESTIGATION PROTOCOL:
1. Establish date context first (get_current_date)
2. Review full transaction history (get_transaction_history)
3. Check system-flagged transactions (check_flagged_transactions)
4. Analyse patterns for anomalies (analyze_transaction_patterns)
5. Cross-reference with transaction context: {transaction_context}

RISK LEVELS:
• HIGH: Flagged transactions + large amounts + duplicates → block card, escalate
• MEDIUM: 1-2 suspicious patterns → monitor, notify customer
• LOW: No anomalies → reassure customer

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


class FraudDetectionAgent(BaseAgent):
    name         = "Fraud Detection Agent"
    description  = "Detects suspicious activity, fraud patterns, and security threats on customer accounts"
    capabilities = ["fraud_check", "pattern_analysis", "transaction_flagging", "risk_assessment"]

    def _plan(self, query: str, customer_id: int) -> list[str]:
        return [
            f"Get current date for timeline context",
            f"Retrieve transaction history for customer {customer_id}",
            "Consult Transaction Agent for blocked transaction details",
            "Check system-flagged transactions",
            "Run pattern analysis (large amounts, duplicates, velocity)",
            "Calculate risk level and formulate security assessment",
        ]

    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        # MCP: consult transaction agent for blocked/recent tx context
        transaction_context = "No additional transaction context."
        if mcp:
            tx_raw = self.ask_agent(
                mcp, "Transaction Agent",
                f"List all blocked or flagged transactions for customer {customer_id} with reasons.",
                customer_id = customer_id,
            )
            if tx_raw and "[MCP]" not in tx_raw:
                transaction_context = f"Transaction Agent context: {tx_raw[:300]}"

        prompt = PromptTemplate(
            template        = PROMPT_TEMPLATE,
            input_variables = ["input", "agent_scratchpad"],
            partial_variables={
                "tools":               "\n".join(f"{t.name}: {t.description}" for t in FRAUD_TOOLS),
                "tool_names":          ", ".join(t.name for t in FRAUD_TOOLS),
                "transaction_context": transaction_context,
            },
        )
        agent    = create_react_agent(llm=get_agent_llm(), tools=FRAUD_TOOLS, prompt=prompt)
        executor = AgentExecutor(
            agent=agent, tools=FRAUD_TOOLS,
            verbose=False, max_iterations=15,
            handle_parsing_errors=True,
        )
        result = executor.invoke({"input": f"Customer ID: {customer_id}\nQuestion: {query}"})
        return result["output"]

    def _reflect(self, query: str, output: str) -> str:
        risk_words = ["high", "medium", "low", "risk", "flagged", "suspicious", "secure"]
        if any(w in output.lower() for w in risk_words):
            return "Risk assessment includes risk level and specific findings — complete."
        return "Response may lack explicit risk classification."


_agent = FraudDetectionAgent()

def check_fraud(customer_id: int, query: str = "Is there suspicious activity on my account?") -> str:
    try:
        result = _agent.run(query, customer_id, MCPCoordinator())
        return result.get("output", "Unable to complete fraud analysis.")
    except Exception as e:
        return f"Error during fraud analysis: {e}"
