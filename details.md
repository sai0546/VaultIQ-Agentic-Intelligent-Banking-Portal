# VaultIQ — Intelligent Banking Portal v3.0

## Project Overview
VaultIQ is a Streamlit-based intelligent banking portal with a split-screen animated login, full customer dashboard (account card, credit gauge, stat strip, functional quick-action panels), AI assistant, loans tab, transactions tab, a role-based staff portal (admin / manager / developer), CSS-variable light/dark slide toggle, Redis-backed cache, agentic AI (Plan → Execute → Reflect), and MCP inter-agent communication.

## Running the App
```
streamlit run app.py --server.port 5000 --server.address 0.0.0.0
```
Streamlit config in `.streamlit/config.toml` suppresses the email prompt and pins port 5000.

## Architecture

### Entry Point
- `app.py` — Main Streamlit app (≈1650 lines): split-screen login, customer portal (4 tabs), staff portal (role-based), quick-action panels, AI pipeline, cross-customer guard.

### Auth (`auth/`)
- `auth/auth.py` — CSV-based customer login + STAFF_USERS dict for admin/manager/developer. `enforce_access()` enforces per-customer data isolation. `STAFF_ROLES = {"admin","manager","developer"}` used for role gating throughout.

### LLM (`llm/`)
- `llm/groq_client.py` — LangChain + Groq (LLaMA 3.3-70b). `detect_intent()` classifies queries; `format_response()` formats agent output.

### MCP — Model Context Protocol (`mcp/`)
- `mcp/messages.py` — Typed messages: ConsultRequest, ConsultResponse, Plan, Reflect, Broadcast, Error
- `mcp/registry.py` — Global agent registry singleton
- `mcp/coordinator.py` — Per-request coordinator: `consult()`, `broadcast()`, `log_plan()`, `get_trace()`

### Coordinator (`coordinator/`)
- `coordinator/coordinator.py` — Creates a fresh MCPCoordinator per query, enforces access control, routes intent → agent, returns result + MCP trace.

### Agents (`agents/`)
Each agent extends `BaseAgent` (Plan → Execute → Reflect + MCP access):
- `agents/loan_agent.py` — Loan Eligibility
- `agents/transaction_agent.py` — Transaction analysis
- `agents/fraud_agent.py` — Fraud Detection
- `agents/compliance_agent.py` — Compliance rule-checker
- `agents/support_agent.py` — General support + FAISS semantic search

### Utils (`utils/`)
- `utils/redis_client.py` — Redis connection; falls back to fakeredis
- `utils/cache.py` — Redis-backed query cache (SHA-256 keyed, 24h TTL); user stats in Redis hashes
- `utils/logger.py` — Structured logging to `vaultiq.log`
- `utils/process_monitor.py` — psutil system stats and process listing
- `utils/captcha.py` — Alphanumeric CAPTCHA with HTML rendering

### Data (`data/`)
- `customers.csv` — customer_id, name, username, password, account_number, branch, income, credit_score, existing_loans
- `transactions.csv` — transaction_id, customer_id, amount, type, status, reason, date
- `loans.csv` — loan_id, customer_id, amount, status, interest_rate, tenure_months

### Tests (`tests/`)
- `tests/test_all.py` — 61 test cases covering auth (incl. manager/developer roles), CAPTCHA, Redis/cache, cross-customer guard, MCP, data integrity, helpers, intent detection, process monitor, end-to-end mocks.

## Visual Design
- **Split-screen login**: Left = animated gradient brand panel, Right = Customer / Staff tabs with CAPTCHA
- **CSS slide toggle**: `st.toggle()` styled as iOS-style switch with CSS for light/dark mode
- **CSS variable system**: 50+ variables, all switch instantly on toggle
- **Account card**: Credit-card gradient with masked account number, balance, holder name
- **Credit score gauge**: SVG arc gauge with colour-coded rating
- **Quick action panels**: Transfer, Pay Bills, Invest, Statement — clicking each opens an inline functional panel:
  - Transfer: form with beneficiary, bank, amount → success with reference number
  - Pay Bills: form with biller type, consumer ID, amount → success confirmation
  - Invest: FD rate table + SIP mutual fund options
  - Statement: summary metrics + full table + CSV download
- **Transaction list**: Type icon, status badge, colour-coded amount
- **Admin/staff role cards**: colour-coded badge (red=admin, yellow=manager, green=developer)

## Role-Based Staff Portal
| Role | Portal Label | Tabs Available | Sidebar Actions |
|------|-------------|----------------|-----------------|
| admin | Admin Monitoring Dashboard | Overview, Users, Search, Processes, MCP Registry, Live Log | Clear Cache, Reset All Limits |
| manager | Business Intelligence Dashboard | Overview, Customers, Search, Reports | Export Report |
| developer | Platform Engineering Dashboard | System Processes, MCP Registry, Live Log, Cache Inspector | Clear Cache |

## Demo Accounts
### Customer Portal
| Username | Password | Name |
|----------|----------|------|
| arjun | arjun123 | Arjun Das |
| rahul | rahul123 | Rahul Sharma |
| anita | anita123 | Anita Patel |
| vikram | vikram123 | Vikram Singh |
| priya | priya123 | Priya Menon |

### Staff / Admin Portal
| Username | Password | Role | Name |
|----------|----------|------|------|
| admin | admin123 | Administrator | System Administrator |
| manager | manager123 | Manager | Preethi Nair |
| developer | dev123 | Developer | Rohan Mehta |

## Configuration
- `DAILY_LIMIT = 5` — Max AI queries per user per day
- `GROQ_API_KEY` — Required secret (`.streamlit/secrets.toml`)
- `REDIS_URL` — Optional env var (defaults to fakeredis)
- Groq model: `llama-3.3-70b-versatile`

## Dependencies
`streamlit`, `langchain`, `langchain-groq`, `langchain-community`, `langchain-core`, `faiss-cpu`, `sentence-transformers`, `groq`, `pandas`, `scikit-learn`, `redis`, `fakeredis`, `psutil`, `pydantic`, `tiktoken`
