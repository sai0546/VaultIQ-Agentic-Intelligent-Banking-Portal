# <div align="center">VaultIQ</div>
<div align="center">

### Intelligent Banking Portal with Multi-Agent AI Assistance

**A Streamlit-based banking experience that combines customer self-service,**
**staff operations, and a chain of specialist AI agents for secure account support.**

<br/>

**— Agentic AI —**

![Groq](https://img.shields.io/badge/Groq-F55036?style=for-the-badge&logo=groq&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=chainlink&logoColor=white)
![Multi-Agent Systems](https://img.shields.io/badge/Multi--Agent_Systems-6D28D9?style=for-the-badge&logo=robot&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-0F172A?style=for-the-badge&logo=protocolsdotio&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-2563EB?style=for-the-badge&logo=meta&logoColor=white)

<br/>

**— Languages & Frameworks —**

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)

<br/>

**— AI / Search / ML —**

![Sentence Transformers](https://img.shields.io/badge/Sentence_Transformers-0EA5E9?style=for-the-badge&logo=huggingface&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![LLaMA](https://img.shields.io/badge/LLaMA_3.3_70B-111827?style=for-the-badge&logo=meta&logoColor=white)

<br/>

**— Caching / Monitoring / Tooling —**

![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![In-Memory Fallback](https://img.shields.io/badge/In--Memory_Fallback-10B981?style=for-the-badge&logo=buffer&logoColor=white)
![psutil](https://img.shields.io/badge/psutil-334155?style=for-the-badge&logo=windows-terminal&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

</div>

---

## What is VaultIQ?

**VaultIQ** is an intelligent banking portal built as a single-process Streamlit application. It blends a modern customer dashboard, role-based staff tools, and a multi-agent AI backend that can classify intent, route requests to specialist banking agents, consult peer agents through MCP, and return customer-safe answers in natural language.

The platform is designed to demonstrate more than just a chatbot. It includes loan workflows, transaction analysis, fraud review, compliance validation, secure staff messaging, query caching, usage tracking, and system monitoring inside one cohesive banking experience.

> Ask about your account, loans, suspicious activity, blocked transactions, or compliance status and VaultIQ routes the question to the right specialist agent automatically.

---

## Why VaultIQ?

Banking support is rarely one-dimensional. A customer may ask a simple question that actually needs transaction history, fraud signals, compliance checks, and customer support context to answer safely.

| Problem | VaultIQ Solution |
|---|---|
| Customers need instant help for account issues | AI Assistant routes each query to the right banking specialist |
| One support agent rarely has full context | MCP lets agents consult each other mid-execution |
| Loan handling is usually disconnected from customer UI | Built-in application, review, approval, and notification workflow |
| Suspicious activity questions need careful reasoning | Fraud Agent analyzes patterns and can consult Transaction Agent |
| Staff need oversight, not just chat output | Admin and developer views include logs, cache stats, process monitoring, and agent registry visibility |
| Local demos often break when Redis is unavailable | Cache layer now falls back cleanly to in-memory storage for development |

---

## System Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                                VaultIQ Platform                             │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │                        Streamlit Application                           │  │
│  │                              app.py                                    │  │
│  │                                                                        │  │
│  │  Customer Portal                 Staff / Admin Portal                  │  │
│  │  - Overview                      - Dashboard                           │  │
│  │  - AI Assistant                  - Customers / Loans / Transactions    │  │
│  │  - Loans                         - Cache & Stats                       │  │
│  │  - Transactions                  - System Monitor                      │  │
│  │  - Messages                      - Logs / MCP Registry                 │  │
│  └──────────────────────────────┬─────────────────────────────────────────┘  │
│                                 │                                            │
│                    ┌────────────▼────────────┐                               │
│                    │     Coordinator Layer    │                               │
│                    │  intent -> route -> MCP  │                               │
│                    └────────────┬────────────┘                               │
│                                 │                                            │
│         ┌───────────────────────┼────────────────────────┐                   │
│         │                       │                        │                   │
│  ┌──────▼──────┐        ┌───────▼────────┐      ┌────────▼────────┐         │
│  │ Groq LLM    │        │ Agent Registry │      │ MCP Coordinator │         │
│  │ LLaMA 3.3   │        │ Global single- │      │ Per-request     │         │
│  │ via LangChain│       │ ton of agents  │      │ trace + consult │         │
│  └──────┬──────┘        └───────┬────────┘      └────────┬────────┘         │
│         │                       │                        │                   │
│  ┌──────▼────────────────────────────────────────────────▼──────────────┐    │
│  │ Specialist Agents                                                     │    │
│  │ Loan Eligibility · Transaction · Fraud Detection · Compliance ·      │    │
│  │ Support                                                               │    │
│  └──────┬───────────────────────────────────────────────────────────────┘    │
│         │                                                                    │
│  ┌──────▼───────────────────────────────────────────────────────────────┐    │
│  │ Data + Infra                                                         │    │
│  │ CSV / JSON persistence · FAISS vector index · cache/stats backend   │    │
│  │ structured logs · process monitoring                                 │    │
│  └───────────────────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## The Multi-Agent Flow

At the heart of VaultIQ is a request pipeline that classifies intent, routes to a specialist, optionally consults peer agents via MCP, and then formats the result into a safe customer-facing response.

```text
Customer Query
     │
     ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 1 — Query Guard                                        ║
║                                                              ║
║ Detects cross-customer requests before any LLM call.         ║
║ If a customer asks about someone else's account,             ║
║ the request is blocked immediately.                          ║
╚══════════════════════╦═══════════════════════════════════════╝
                       ║
                       ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 2 — Cache Check                                        ║
║                                                              ║
║ Looks up a normalized query hash using username +           ║
║ customer_id + prompt text.                                  ║
║ Cache hit -> return stored answer instantly.                ║
╚══════════════════════╦═══════════════════════════════════════╝
                       ║
                       ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 3 — Intent Detection                                   ║
║                                                              ║
║ Groq LLaMA classifies the query into one of:                ║
║ - loan_check                                                 ║
║ - transaction_issue                                          ║
║ - fraud_check                                                ║
║ - compliance_check                                           ║
║ - general_query                                              ║
╚══════════════════════╦═══════════════════════════════════════╝
                       ║
                       ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 4 — Coordinator Routing                                ║
║                                                              ║
║ The coordinator enforces access rules, creates a fresh MCP  ║
║ trace for the request, and routes execution to the matched  ║
║ specialist agent.                                           ║
╚══════════════════════╦═══════════════════════════════════════╝
                       ║
                       ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 5 — Agent Lifecycle                                    ║
║                                                              ║
║ Every agent follows:                                         ║
║ Plan -> Execute -> Reflect                                   ║
║                                                              ║
║ During execution, agents may consult other agents through    ║
║ MCP to gather compliance, fraud, or transaction context.     ║
╚══════════════════════╦═══════════════════════════════════════╝
                       ║
                       ▼
╔══════════════════════════════════════════════════════════════╗
║ STEP 6 — Response Formatting                                ║
║                                                              ║
║ Raw agent output is rewritten into a concise, customer-      ║
║ friendly answer that avoids internal implementation details. ║
╚══════════════════════╩═══════════════════════════════════════╝
                       │
                       ▼
             Final Customer Answer in Streamlit
```

---

## The Five Specialist Agents

| Agent | Intent | Responsibility |
|---|---|---|
| **Loan Eligibility Agent** | `loan_check` | Evaluates income, credit score, active loans, EMI ratio, and maximum loan amount |
| **Transaction Agent** | `transaction_issue` | Explains blocked, failed, or declined transactions and next steps |
| **Fraud Detection Agent** | `fraud_check` | Reviews suspicious patterns, flagged activity, large amounts, and risk level |
| **Compliance Agent** | `compliance_check` | Validates account behavior against banking and internal rules |
| **Support Agent** | `general_query` | Uses semantic ticket search and MCP-assisted fallback for general account support |

### Agent collaboration map

```text
Loan Eligibility Agent ────── consults ──────► Compliance Agent
Transaction Agent      ────── consults ──────► Compliance Agent
Fraud Detection Agent  ────── consults ──────► Transaction Agent

Support Agent
  ├── consults Loan Eligibility Agent   (loan / EMI / credit queries)
  ├── consults Fraud Detection Agent    (fraud / suspicious queries)
  └── consults Transaction Agent        (block / decline / transfer queries)
```

---

## Key Product Features

### Customer Portal

- **Overview** with balance, credit score, quick actions, and recent transactions
- **AI Assistant** for account support, fraud checks, loan eligibility, and transaction questions
- **Loans** tab with application flow, active loans, and decision notifications
- **Transactions** tab for history review and issue analysis
- **Messages** tab for customer-to-staff communication

### Staff / Admin Portal

- **Role-based access** for `admin`, `manager`, and `developer`
- **Loan review workflows** for approval / rejection with remarks
- **Customer oversight** across accounts, loans, and transactions
- **Cache and usage analytics** including token counts and estimated AI cost
- **System monitoring** via process, CPU, RAM, and disk stats
- **Log access and MCP registry inspection** for debugging and development

### Security / Safety

- CAPTCHA-protected login
- Cross-customer data guard before LLM execution
- Role-based access control for customer vs staff scopes
- Structured logging for access denial, query success, errors, and admin actions

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **UI** | Streamlit | Single-process web application and role-based portals |
| **LLM Provider** | Groq `llama-3.3-70b-versatile` | Intent detection and customer-facing response generation |
| **Agent Framework** | LangChain + ReAct agents | Tool-using specialist agents with structured execution |
| **Agent Communication** | MCP (`mcp/`) | Inter-agent consult requests, message traces, and registry |
| **Vector Search** | FAISS + sentence-transformers | Semantic support ticket retrieval |
| **Data Layer** | Pandas + CSV / JSON files | Customer, loan, message, and transaction persistence |
| **ML Utilities** | scikit-learn + NumPy | Similarity and data-processing support |
| **Cache / Stats** | Redis / fakeredis / in-memory fallback | Query caching and per-user usage metrics |
| **Monitoring** | psutil | Process and machine metrics for the admin view |
| **Testing** | pytest | Local validation across auth, cache, MCP, data, and utilities |

---

## Project Structure

```text
Vault IQ Project/
├── app.py                        # Main Streamlit application
├── requirements.txt
├── safenest.log                  # Structured runtime log
│
├── auth/
│   └── auth.py                   # Login, roles, access control
│
├── agents/
│   ├── base_agent.py             # Shared plan -> execute -> reflect lifecycle
│   ├── loan_agent.py             # Loan eligibility specialist
│   ├── transaction_agent.py      # Transaction issue specialist
│   ├── fraud_agent.py            # Fraud specialist
│   ├── compliance_agent.py       # Compliance specialist
│   ├── support_agent.py          # Semantic support specialist
│   └── tools/                    # LangChain tools per agent
│
├── coordinator/
│   └── coordinator.py            # Intent router -> agent execution
│
├── llm/
│   └── groq_client.py            # Groq + LangChain wrappers
│
├── mcp/
│   ├── coordinator.py            # Per-request MCP bus
│   ├── messages.py               # Typed consult / trace messages
│   └── registry.py               # Global agent registry
│
├── models/
│   └── similarity_model.py
│
├── utils/
│   ├── cache.py
│   ├── redis_client.py
│   ├── logger.py
│   ├── captcha.py
│   └── process_monitor.py
│
├── data/
│   ├── customers.csv
│   ├── transactions.csv
│   ├── loans.csv
│   ├── loan_applications.json
│   ├── messages.json
│   ├── compliance_rules.csv
│   ├── support_tickets.csv
│   └── vector_store/
│
├── tests/
│   └── test_all.py
│
└── docs/
    ├── ARCHITECTURE.md
    ├── AGENTS.md
    ├── MCP.md
    ├── AUTH.md
    ├── DATA_SCHEMA.md
    ├── API.md
    ├── DEPLOYMENT.md
    └── TESTING.md
```

---

## Demo Credentials

### Customer accounts

| Username | Password | Name |
|---|---|---|
| `arjun` | `arjun123` | Arjun Das |
| `rahul` | `rahul123` | Rahul Sharma |
| `anita` | `anita123` | Anita Patel |
| `vikram` | `vikram123` | Vikram Singh |
| `priya` | `priya123` | Priya Menon |

### Staff accounts

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | `admin` |
| `manager` | `manager123` | `manager` |
| `developer` | `dev123` | `developer` |

---

## Running Locally

### Prerequisites

- Python `3.10+` works locally for this project
- Python `3.11+` is still the recommended target in the original docs
- A Groq API key from [console.groq.com](https://console.groq.com/)

### 1. Clone or open the project

```bash
git clone <your-repo-url>
cd "Vault IQ Project"
```

### 2. Create a virtual environment

#### Windows PowerShell

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

#### Mac / Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Streamlit secrets

Create `.streamlit/secrets.toml`:

```toml
GROQ_API_KEY = "gsk_your_actual_key_here"
```

### 5. Run the app

This project is currently configured to run locally on `localhost:5001` by default:

```bash
streamlit run app.py
```

Then open:

- [http://localhost:5001](http://localhost:5001)

If you want to override the port manually:

```bash
streamlit run app.py --server.port 5001 --server.address localhost
```

---

## Running Tests

```bash
python -m pytest tests/test_all.py -v
```

The test suite covers authentication, CAPTCHA, cache behavior, MCP messaging, intent routing, data integrity, process monitoring, and usage statistics.

---

## Documentation Index

| File | Description |
|---|---|
| `docs/ARCHITECTURE.md` | High-level design, request lifecycle, portal sections, persistence layer |
| `docs/AGENTS.md` | All five agents, tools, consultation paths, and reflection rules |
| `docs/MCP.md` | Model Context Protocol design and message flow |
| `docs/AUTH.md` | Authentication, authorization, and cross-customer guard behavior |
| `docs/DATA_SCHEMA.md` | CSV / JSON schema reference |
| `docs/API.md` | Module-level reference for imports and helper functions |
| `docs/DEPLOYMENT.md` | Deployment and environment guidance |
| `docs/TESTING.md` | Coverage map and test suite rationale |

---

## Engineering Highlights

- **Multi-agent by design**: VaultIQ does not use a single monolithic assistant. It routes requests to specialist agents with distinct prompts, tools, and reflection logic.
- **Real inter-agent coordination**: MCP provides structured consult requests, responses, trace logging, and runtime registry lookup.
- **Practical banking workflows**: The app is not only a chatbot; it includes loans, secure messaging, transaction review, and staff operations.
- **Semantic support search**: The Support Agent can search similar historical support tickets through FAISS before escalating or consulting another specialist.
- **Operational visibility**: Admin and developer views expose query stats, logs, system processes, and registered agents.
- **Resilient local development**: Cache/storage now degrades gracefully to in-memory mode when Redis and fakeredis are unavailable.

---

<div align="center">

Built with Python, Streamlit, LangChain, Groq, FAISS, Pandas, and a multi-agent MCP architecture.

</div>
