"""
agents/loan_agent.py — Advanced Loan Eligibility Agent
========================================================
Uses LangChain ReAct + Planning + Reflection + MCP inter-agent consultation.
Consults the Compliance Agent to cross-check EMI rules before deciding.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate

from agents.base_agent   import BaseAgent
from agents.tools.loan_tools import LOAN_TOOLS
from llm.groq_client     import get_agent_llm
from mcp.coordinator     import MCPCoordinator


PROMPT_TEMPLATE = """You are an expert Loan Eligibility Specialist at SafeNest Bank.
You have deep knowledge of credit assessment, income analysis, and banking regulations.

Available tools:
{tools}

MANDATORY REASONING FORMAT:
Question: {input}
Thought: Carefully analyse what data I need to assess loan eligibility
Action: one of [{tool_names}]
Action Input: the exact input for the tool
Observation: the tool result
... (repeat Thought/Action/Action Input/Observation as needed)
Thought: I now have all data to give a definitive answer
Final Answer: A clear, professional eligibility decision with specific amount and reasoning

DECISION CRITERIA:
• Income ≥ Rs.30,000/month required
• Credit score ≥ 650 required  
• Active loans < 2 allowed
• Max loan = (income - 10,000) × 60
• Always check both profile AND active loans before deciding

COMPLIANCE NOTE: {compliance_context}

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


class LoanEligibilityAgent(BaseAgent):
    name         = "Loan Eligibility Agent"
    description  = "Evaluates personal loan eligibility based on income, credit score, and existing loans"
    capabilities = ["loan_check", "credit_assessment", "eligibility_calculation"]

    def _plan(self, query: str, customer_id: int) -> list[str]:
        return [
            f"Retrieve customer profile (ID: {customer_id})",
            "Fetch active loan count and details",
            "Consult Compliance Agent for EMI ratio rules",
            "Run eligibility calculation with all factors",
            "Synthesise final eligibility decision with amount",
        ]

    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        # MCP: consult compliance agent for live EMI ratio
        compliance_context = "Standard EMI ratio rules apply (≤40% of income)."
        if mcp:
            compliance_raw = self.ask_agent(
                mcp, "Compliance Agent",
                f"What is the current EMI compliance status for customer {customer_id}? "
                "Is their EMI-to-income ratio within limits?",
                customer_id = customer_id,
            )
            if compliance_raw and "[MCP]" not in compliance_raw:
                compliance_context = f"Live compliance check: {compliance_raw[:200]}"

        prompt = PromptTemplate(
            template        = PROMPT_TEMPLATE,
            input_variables = ["input", "agent_scratchpad"],
            partial_variables={
                "tools":              "\n".join(f"{t.name}: {t.description}" for t in LOAN_TOOLS),
                "tool_names":         ", ".join(t.name for t in LOAN_TOOLS),
                "compliance_context": compliance_context,
            },
        )
        agent    = create_react_agent(llm=get_agent_llm(), tools=LOAN_TOOLS, prompt=prompt)
        executor = AgentExecutor(
            agent=agent, tools=LOAN_TOOLS,
            verbose=False, max_iterations=12,
            handle_parsing_errors=True,
        )
        result = executor.invoke({"input": f"Customer ID: {customer_id}\nQuestion: {query}"})
        return result["output"]

    def _reflect(self, query: str, output: str) -> str:
        if "eligible" in output.lower() and "rs." in output.lower():
            return "Decision includes eligibility status and loan amount — complete."
        if "not eligible" in output.lower() or "ineligible" in output.lower():
            return "Rejection clearly stated with reasons — complete."
        return "Response may lack specific loan amount or clear decision."


# Module-level singleton & backward-compat shim
_agent = LoanEligibilityAgent()

def check_eligibility(customer_id: int, query: str = "Am I eligible for a personal loan?") -> str:
    try:
        result = _agent.run(query, customer_id, MCPCoordinator())
        return result.get("output", "Unable to determine eligibility.")
    except Exception as e:
        return f"Error processing loan eligibility: {e}"
