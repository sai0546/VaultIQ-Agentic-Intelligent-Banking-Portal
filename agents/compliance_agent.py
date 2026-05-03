"""
agents/compliance_agent.py — Advanced Compliance Agent
========================================================
Validates account compliance against all banking rules.
Acts as the authoritative rule-checker that other agents consult via MCP.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate

from agents.base_agent              import BaseAgent
from agents.tools.compliance_tools  import COMPLIANCE_TOOLS
from llm.groq_client                import get_agent_llm
from mcp.coordinator                import MCPCoordinator


PROMPT_TEMPLATE = """You are a Banking Compliance Officer at SafeNest Bank.
You validate customer accounts against RBI banking regulations and internal policies.

Available tools:
{tools}

MANDATORY REASONING FORMAT:
Question: {input}
Thought: Identify which compliance rules need to be checked
Action: one of [{tool_names}]
Action Input: the exact input for the tool
Observation: the tool result
... (repeat for all relevant checks)
Thought: I have completed all compliance validations
Final Answer: A structured compliance report with: overall status (COMPLIANT/NON-COMPLIANT), 
specific violations found (if any), and recommended remediation steps

COMPLIANCE FRAMEWORK:
• EMI-to-income ratio must be ≤ 40% (Rule R003)
• Maximum 2 active loans allowed (Rule R005)
• Credit score minimum 650 for new loans (Rule R004)
• Daily transfer limit Rs.15,000 (Rule R001)
• Large transaction threshold Rs.50,000 triggers fraud review (Rule R002)

VALIDATION SEQUENCE:
1. Retrieve all compliance rules first (get_compliance_rules)
2. Check EMI ratio (check_emi_ratio)
3. Check active loan count (check_loan_count)
4. Run full validation (validate_account_compliance)

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


class ComplianceAgent(BaseAgent):
    name         = "Compliance Agent"
    description  = "Validates accounts against banking regulations, EMI ratios, and loan limits"
    capabilities = ["compliance_check", "emi_validation", "rule_enforcement", "regulatory_reporting"]

    def _plan(self, query: str, customer_id: int) -> list[str]:
        return [
            "Retrieve all active compliance rules and thresholds",
            f"Check EMI-to-income ratio for customer {customer_id}",
            "Verify active loan count against maximum allowed",
            "Run full compliance validation",
            "Generate structured compliance report with violations and remediation",
        ]

    def _execute(self, query: str, customer_id: int, mcp: MCPCoordinator) -> str:
        prompt = PromptTemplate(
            template        = PROMPT_TEMPLATE,
            input_variables = ["input", "agent_scratchpad"],
            partial_variables={
                "tools":      "\n".join(f"{t.name}: {t.description}" for t in COMPLIANCE_TOOLS),
                "tool_names": ", ".join(t.name for t in COMPLIANCE_TOOLS),
            },
        )
        agent    = create_react_agent(llm=get_agent_llm(), tools=COMPLIANCE_TOOLS, prompt=prompt)
        executor = AgentExecutor(
            agent=agent, tools=COMPLIANCE_TOOLS,
            verbose=False, max_iterations=12,
            handle_parsing_errors=True,
        )
        result = executor.invoke({"input": f"Customer ID: {customer_id}\nQuestion: {query}"})
        return result["output"]

    def _reflect(self, query: str, output: str) -> str:
        status_words = ["compliant", "non-compliant", "violation", "passed", "failed"]
        if any(w in output.lower() for w in status_words):
            return "Compliance status clearly stated with rule references — complete."
        return "Output may lack explicit COMPLIANT/NON-COMPLIANT verdict."


_agent = ComplianceAgent()

def check_compliance(customer_id: int, query: str = "Is my account compliant with banking rules?") -> str:
    try:
        result = _agent.run(query, customer_id, MCPCoordinator())
        return result.get("output", "Unable to complete compliance check.")
    except Exception as e:
        return f"Error during compliance check: {e}"
