"""
app.py  —  VaultIQ v4.0
========================
• Split-screen animated login
• Customer portal: custom nav tabs (Overview, AI, Loans, Transactions, Messages)
• Quick action buttons — single layer, icon-only card + clean button
• Loan application workflow: apply → manager notified → approve/reject → customer updated
• Messaging system: customer ↔ staff, inbox, notification badges
• Admin portal: role-based tabs + Loan Requests + Messages for manager/admin
• CSS slide toggle for dark/light mode
• Redis cache, MCP inter-agent comms, agentic AI
"""

import streamlit as st
import sys, os, re, math, json, random, string
from datetime import date, datetime
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from auth.auth               import login, is_logged_in, STAFF_ROLES
from llm.groq_client         import detect_intent, format_response
from coordinator.coordinator import route
from utils.cache import (
    get as cache_get, set as cache_set,
    record_usage, record_cache_hit,
    get_all_user_stats, clear_cache, cache_size, get_cache_info,
)
from utils.logger import (
    log_login, log_query, log_access_denied,
    log_cache_hit, log_error, log_admin_action, log_logout,
)
from utils.captcha         import generate_captcha, verify_captcha, captcha_html
from utils.process_monitor import get_system_stats, get_python_processes, get_agent_registry_info

# ── Paths ──────────────────────────────────────────────────────
C_PATH         = os.path.join(BASE, "data", "customers.csv")
T_PATH         = os.path.join(BASE, "data", "transactions.csv")
L_PATH         = os.path.join(BASE, "data", "loans.csv")
LOAN_APPS_PATH = os.path.join(BASE, "data", "loan_applications.json")
MESSAGES_PATH  = os.path.join(BASE, "data", "messages.json")

DAILY_LIMIT = 5

# ─── Page config ───────────────────────────────────────────────
st.set_page_config(
    page_title="VaultIQ — Intelligent Banking",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Session state defaults ─────────────────────────────────────
for k, v in {
    "logged_in_user": None,
    "history":        [],
    "daily_counts":   {},
    "used_chips":     [],
    "submit_query":   "",
    "login_tab":      "customer",
    "captcha_code":   "",
    "show_password":  False,
    "theme":          "light",
    "active_action":  None,
    "action_done":    {},
    "cust_tab":       "overview",
    "loan_form_done": False,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not st.session_state.captcha_code:
    st.session_state.captcha_code = generate_captcha()

IS_DARK = st.session_state.theme == "dark"

# ════════════════════════════════════════════════════════════════
#  CSS THEME SYSTEM
# ════════════════════════════════════════════════════════════════
LIGHT = """
  --bg:#F0F4FD; --bg2:#E6EBF8;
  --surface:#FFFFFF; --surface2:#F7F9FE; --surface3:#EEF2FC;
  --border:#D8E0F0; --border2:#B8C4DF;
  --primary:#0047CC; --primary2:#0052EB; --primary-dim:#EBF0FF; --primary-text:#FFFFFF;
  --accent:#E88B00; --accent-bg:#FFF8E6; --accent-border:#F5C842;
  --success:#007A4C; --success-bg:#E6F7F0; --success-bdr:#A3D9C0;
  --danger:#C9190B;  --danger-bg:#FFF0EE; --danger-bdr:#F5C0BC;
  --warn:#B05800;    --warn-bg:#FFF4E5;   --warn-bdr:#F5C842;
  --muted:#6B7A9F; --muted2:#9BA8C4;
  --text:#0D1B40;  --text2:#2C3E70;
  --card-sh:0 2px 16px rgba(0,71,204,.07);
  --card-sh2:0 6px 28px rgba(0,71,204,.14);
  --sb-bg:#0D1B40; --sb-text:#94A7D0; --sb-head:#FFFFFF;
  --sb-border:rgba(255,255,255,.08); --sb-hover:rgba(255,255,255,.07); --sb-btn:rgba(255,255,255,.07);
  --input-bg:#FFFFFF; --input-bdr:#C5D0E8; --input-focus:#0047CC;
  --tab-act-bg:#0047CC; --tab-act-txt:#FFFFFF; --tab-idle-bg:#F0F4FD;
  --tab-idle-txt:#6B7A9F; --tab-bdr:#D8E0F0;
  --pill-a-bg:#EBF0FF; --pill-a-txt:#0047CC;
  --mcp-bg:#F4F0FF; --mcp-bdr:#C8B8F8; --mcp:#6C35E0;
  --scroll:rgba(0,71,204,.15);
  --brand-grad1:#0D1B40; --brand-grad2:#0A2A6E; --brand-grad3:#0047CC;
  --card-grad1:#0047CC;  --card-grad2:#0A2A6E;  --card-grad3:#003299;
  --ap-bg:#F7F9FF; --ap-bdr:#C8D6F5;
  --tog-off:#CBD5E0; --tog-on:#0047CC;
  --msg-mine:#EBF0FF; --msg-other:#F7F9FE;
  --notif-bg:#C9190B;
"""

DARK = """
  --bg:#07101E; --bg2:#0B1728;
  --surface:#0F1C30; --surface2:#162338; --surface3:#1C2D44;
  --border:#1E3050; --border2:#2A4068;
  --primary:#3B82F6; --primary2:#5B9AF8; --primary-dim:#0F2040; --primary-text:#FFFFFF;
  --accent:#FFC043; --accent-bg:#1A1200; --accent-border:#7A4C00;
  --success:#34D399; --success-bg:#022B1A; --success-bdr:#065F3A;
  --danger:#F87171;  --danger-bg:#200A0A; --danger-bdr:#7F1D1D;
  --warn:#FBBF24;    --warn-bg:#1A0F00;   --warn-bdr:#6B3A00;
  --muted:#8BA3CC; --muted2:#5C7898;
  --text:#E2EAF8;  --text2:#A8BEDF;
  --card-sh:0 2px 16px rgba(0,0,0,.35);
  --card-sh2:0 8px 32px rgba(0,0,0,.55);
  --sb-bg:#070D1A; --sb-text:#7A94BE; --sb-head:#E2EAF8;
  --sb-border:rgba(255,255,255,.05); --sb-hover:rgba(255,255,255,.05); --sb-btn:rgba(255,255,255,.05);
  --input-bg:#0F1C30; --input-bdr:#1E3050; --input-focus:#3B82F6;
  --tab-act-bg:#3B82F6; --tab-act-txt:#FFFFFF; --tab-idle-bg:#0F1C30;
  --tab-idle-txt:#8BA3CC; --tab-bdr:#1E3050;
  --pill-a-bg:#0F2040; --pill-a-txt:#60A5FA;
  --mcp-bg:#100A28; --mcp-bdr:#3D1F8C; --mcp:#A78BFA;
  --scroll:rgba(59,130,246,.2);
  --brand-grad1:#070D1A; --brand-grad2:#0B1728; --brand-grad3:#0F2040;
  --card-grad1:#1E3A70;  --card-grad2:#0F2040;  --card-grad3:#0A1628;
  --ap-bg:#0F1C30; --ap-bdr:#1E3050;
  --tog-off:#2A3F5F; --tog-on:#3B82F6;
  --msg-mine:#0F2040; --msg-other:#162338;
  --notif-bg:#F87171;
"""

V = DARK if IS_DARK else LIGHT

st.markdown(f"""<style>
:root {{ {V} }}
*,*::before,*::after {{ box-sizing:border-box; }}
::-webkit-scrollbar {{ width:5px;height:5px; }}
::-webkit-scrollbar-thumb {{ background:var(--scroll);border-radius:4px; }}

[data-testid="stAppViewContainer"] {{ background:var(--bg) !important; transition:background .3s; }}
[data-testid="stMainBlockContainer"] {{ padding-top:.7rem !important; }}

/* ── Sidebar ── */
[data-testid="stSidebar"] {{
  background:var(--sb-bg) !important;
  border-right:1px solid var(--sb-border) !important;
}}
[data-testid="stSidebar"] * {{ color:var(--sb-text) !important; }}
[data-testid="stSidebar"] hr {{ border-color:var(--sb-border) !important; margin:.5rem 0 !important; }}
[data-testid="stSidebar"] .stButton>button {{
  background:var(--sb-btn) !important; border:1px solid var(--sb-border) !important;
  color:var(--sb-text) !important; border-radius:10px !important;
  font-weight:600 !important; transition:background .15s !important;
}}
[data-testid="stSidebar"] .stButton>button:hover {{
  background:var(--sb-hover) !important; border-color:rgba(255,255,255,.15) !important;
}}

/* ── st.toggle (iOS-style slide switch) ── */
[data-testid="stToggleSwitch"] {{ display:flex; align-items:center; gap:.6rem; margin:.2rem 0 !important; }}
[data-testid="stToggleSwitch"] > label {{
  color:var(--sb-text) !important; font-weight:600 !important;
  font-size:.82rem !important; cursor:pointer !important;
}}
[data-testid="stToggleSwitch"] [role="switch"] {{
  width:44px !important; height:24px !important;
  border-radius:12px !important; background:var(--tog-off) !important;
  border:none !important; transition:background .25s !important;
  position:relative !important; flex-shrink:0 !important;
  outline:none !important;
}}
[data-testid="stToggleSwitch"] [role="switch"][aria-checked="true"] {{
  background:var(--tog-on) !important;
}}
[data-testid="stToggleSwitch"] [role="switch"]::after {{
  content:'' !important; position:absolute !important;
  top:3px !important; left:3px !important;
  width:18px !important; height:18px !important;
  border-radius:50% !important; background:#fff !important;
  box-shadow:0 1px 4px rgba(0,0,0,.25) !important;
  transition:transform .25s !important;
}}
[data-testid="stToggleSwitch"] [role="switch"][aria-checked="true"]::after {{
  transform:translateX(20px) !important;
}}

/* ── Buttons ── */
.stButton>button {{ border-radius:10px !important; font-weight:700 !important; transition:all .18s !important; }}
.stButton>button:active {{ transform:scale(.97) !important; }}

/* ── Inputs ── */
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input {{
  background:var(--input-bg) !important; border:1.5px solid var(--input-bdr) !important;
  border-radius:10px !important; color:var(--text) !important; transition:border-color .18s,box-shadow .18s !important;
}}
[data-testid="stTextInput"] input:focus,[data-testid="stNumberInput"] input:focus {{
  border-color:var(--input-focus) !important; box-shadow:0 0 0 3px rgba(59,130,246,.15) !important;
}}
[data-testid="stTextInput"] label,[data-testid="stNumberInput"] label {{
  color:var(--text2) !important; font-weight:600 !important; font-size:.83rem !important;
}}
[data-testid="stSelectbox"] select,[data-testid="stSelectbox"] > div {{
  background:var(--input-bg) !important; color:var(--text) !important;
  border-color:var(--input-bdr) !important; border-radius:10px !important;
}}
[data-testid="stTextArea"] textarea {{
  background:var(--input-bg) !important; border:1.5px solid var(--input-bdr) !important;
  border-radius:10px !important; color:var(--text) !important;
}}

/* ── Tabs ── */
[data-testid="stTabs"] [role="tab"] {{
  background:var(--tab-idle-bg) !important; color:var(--tab-idle-txt) !important;
  border-radius:8px 8px 0 0 !important; font-weight:600 !important;
  border:1px solid var(--tab-bdr) !important; border-bottom:none !important;
  transition:all .15s !important;
}}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
  background:var(--tab-act-bg) !important; color:var(--tab-act-txt) !important;
  border-color:var(--tab-act-bg) !important;
}}
[data-testid="stTabs"] [role="tab"]:hover:not([aria-selected="true"]) {{
  background:var(--primary-dim) !important; color:var(--primary) !important;
}}
[data-testid="stTabs"] [role="tablist"] {{ border-bottom:2px solid var(--tab-bdr) !important; gap:4px !important; }}

/* ── Metrics ── */
[data-testid="stMetric"] {{
  background:var(--surface) !important; border:1px solid var(--border) !important;
  border-radius:14px !important; padding:.85rem !important; box-shadow:var(--card-sh) !important;
  transition:box-shadow .2s,transform .15s !important;
}}
[data-testid="stMetric"]:hover {{ box-shadow:var(--card-sh2) !important; transform:translateY(-2px) !important; }}
[data-testid="stMetricLabel"] {{ color:var(--muted) !important; font-size:.74rem !important; font-weight:700 !important; text-transform:uppercase !important; letter-spacing:.05em !important; }}
[data-testid="stMetricValue"] {{ color:var(--text) !important; font-size:1.45rem !important; font-weight:800 !important; }}

/* ── Expanders ── */
[data-testid="stExpander"] {{
  background:var(--surface2) !important; border:1px solid var(--border) !important; border-radius:12px !important;
}}
[data-testid="stExpander"] summary {{ color:var(--text2) !important; font-weight:600 !important; font-size:.83rem !important; }}
[data-testid="stExpander"] summary:hover {{ color:var(--primary) !important; }}
[data-testid="stAlert"] {{ border-radius:12px !important; border-width:1.5px !important; }}
[data-testid="stDataFrame"] {{ border-radius:12px !important; border:1px solid var(--border) !important; overflow:hidden !important; }}
[data-testid="stCode"] {{ background:var(--surface2) !important; border:1px solid var(--border) !important; border-radius:10px !important; }}
hr {{ border-color:var(--border) !important; }}

/* ══ KEYFRAMES ═══════════════════════════════════════════════ */
@keyframes gradShift {{
  0%{{background-position:0% 50%}} 50%{{background-position:100% 50%}} 100%{{background-position:0% 50%}}
}}
@keyframes float1 {{
  0%,100%{{transform:translate(0,0) scale(1)}} 50%{{transform:translate(30px,-25px) scale(1.05)}}
}}
@keyframes float2 {{
  0%,100%{{transform:translate(0,0) scale(1)}} 50%{{transform:translate(-20px,30px) scale(1.08)}}
}}
@keyframes float3 {{
  0%,100%{{transform:translate(0,0) scale(1)}} 50%{{transform:translate(25px,20px) scale(.95)}}
}}
@keyframes fadeUp {{
  from{{opacity:0;transform:translateY(10px)}} to{{opacity:1;transform:translateY(0)}}
}}
@keyframes pulse {{
  0%,100%{{transform:scale(1)}} 50%{{transform:scale(1.08)}}
}}

/* ══ LOGIN ═══════════════════════════════════════════════════ */
.login-brand {{
  border-radius:22px; min-height:86vh;
  background:linear-gradient(-45deg,var(--brand-grad1),var(--brand-grad2),var(--brand-grad3),#0033A0);
  background-size:400% 400%; animation:gradShift 8s ease infinite;
  position:relative; overflow:hidden;
  display:flex; flex-direction:column; justify-content:center;
  padding:2.5rem 2.2rem;
}}
.brand-blob1 {{ position:absolute; width:300px; height:300px; border-radius:50%;
  background:rgba(255,255,255,.04); top:-50px; right:-70px; animation:float1 7s ease-in-out infinite; }}
.brand-blob2 {{ position:absolute; width:200px; height:200px; border-radius:50%;
  background:rgba(255,255,255,.06); bottom:50px; left:-50px; animation:float2 9s ease-in-out infinite; }}
.brand-blob3 {{ position:absolute; width:140px; height:140px; border-radius:50%;
  background:rgba(255,200,0,.07); top:50%; right:30px; animation:float3 11s ease-in-out infinite; }}
.brand-logo {{ display:flex; align-items:center; gap:.7rem; margin-bottom:2rem; z-index:1; }}
.brand-logo-icon {{
  width:48px; height:48px; border-radius:14px;
  background:rgba(255,255,255,.15); backdrop-filter:blur(10px);
  border:1px solid rgba(255,255,255,.25);
  display:flex; align-items:center; justify-content:center;
  box-shadow:0 4px 16px rgba(0,0,0,.22);
}}
.brand-logo-icon svg {{ width:26px; height:26px; fill:#fff; }}
.brand-logo-text {{ font-size:1.55rem; font-weight:900; color:#fff; letter-spacing:-.03em; }}
.brand-logo-text span {{ color:#FFB020; }}
.brand-headline {{ font-size:2.2rem; font-weight:900; color:#fff; line-height:1.15;
  letter-spacing:-.04em; margin-bottom:.8rem; z-index:1; }}
.brand-sub {{ font-size:.95rem; color:rgba(255,255,255,.65); z-index:1; margin-bottom:2rem; line-height:1.6; }}
.brand-feat {{ display:flex; align-items:center; gap:.7rem;
  margin-bottom:.65rem; font-size:.88rem; color:rgba(255,255,255,.82); z-index:1; }}
.brand-feat-dot {{
  width:28px; height:28px; border-radius:8px;
  background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.2);
  display:flex; align-items:center; justify-content:center; flex-shrink:0;
}}
.brand-feat-dot svg {{ width:14px; height:14px; fill:rgba(255,255,255,.9); }}
.brand-badges {{ display:flex; gap:8px; flex-wrap:wrap; z-index:1; margin-top:1.4rem; }}
.brand-badge {{
  border:1px solid rgba(255,255,255,.2); border-radius:7px;
  padding:.25rem .65rem; font-size:.68rem; font-weight:700;
  color:rgba(255,255,255,.75); text-transform:uppercase; letter-spacing:.05em;
  background:rgba(255,255,255,.07); backdrop-filter:blur(5px);
}}
.login-welcome h2 {{ font-size:1.55rem; font-weight:900; color:var(--text); margin:0 0 .25rem; letter-spacing:-.03em; }}
.login-welcome p  {{ color:var(--muted); font-size:.86rem; margin:0 0 1rem; }}
.demo-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:5px; margin-top:.4rem; }}
.demo-item {{
  background:var(--surface2); border:1px solid var(--border);
  border-radius:9px; padding:.35rem .55rem;
  font-size:.73rem; color:var(--text2);
  transition:border-color .15s,background .15s;
}}
.demo-item:hover {{ border-color:var(--primary); background:var(--primary-dim); }}
.demo-item strong {{ color:var(--primary); }}

/* ══ SIDEBAR COMPONENTS ══════════════════════════════════════ */
.sb-brand {{ display:flex; align-items:center; gap:.55rem; margin-bottom:.55rem; }}
.sb-brand-icon {{
  width:34px; height:34px; border-radius:10px;
  background:linear-gradient(135deg,var(--primary),var(--primary2));
  display:flex; align-items:center; justify-content:center;
}}
.sb-brand-icon svg {{ width:18px; height:18px; fill:#fff; }}
.sb-brand-name {{ font-size:1.05rem; font-weight:900; color:var(--sb-head) !important; letter-spacing:-.02em; }}
.sb-brand-name span {{ color:#FFB020 !important; }}
.sb-card {{
  background:rgba(255,255,255,.05); border:1px solid var(--sb-border);
  border-radius:14px; padding:.75rem; margin-bottom:.45rem;
}}
.sb-avatar {{
  width:40px; height:40px; border-radius:11px;
  background:linear-gradient(135deg,rgba(255,255,255,.2),rgba(255,255,255,.07));
  display:flex; align-items:center; justify-content:center;
  font-size:1rem; font-weight:800; color:#fff; margin-bottom:.45rem;
}}
.sb-name {{ font-size:.92rem; font-weight:700; color:var(--sb-head) !important; margin-bottom:.35rem; }}
.sb-row {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:.18rem; }}
.sb-lbl {{ font-size:.66rem; color:var(--muted2) !important; font-weight:600; text-transform:uppercase; letter-spacing:.06em; }}
.sb-val {{ font-size:.72rem; color:var(--sb-text) !important; font-weight:500; text-align:right; max-width:60%; word-break:break-all; }}
.sb-role-badge {{
  display:inline-block; padding:.12rem .45rem; border-radius:5px;
  font-size:.64rem; font-weight:700; text-transform:uppercase; letter-spacing:.05em; margin-top:.25rem;
}}
.rb-admin {{ background:rgba(248,113,113,.18); color:#F87171; }}
.rb-manager {{ background:rgba(251,191,36,.18); color:#FBBF24; }}
.rb-developer {{ background:rgba(52,211,153,.18); color:#34D399; }}
.tok-wrap {{
  background:rgba(255,255,255,.04); border:1px solid var(--sb-border);
  border-radius:11px; padding:.55rem .8rem; margin-bottom:.4rem;
}}
.tok-lbl {{ font-size:.7rem; font-weight:700; color:var(--sb-head) !important; margin-bottom:.2rem; }}
.tok-track {{ background:rgba(255,255,255,.1); border-radius:3px; height:5px; }}
.tok-fill  {{ border-radius:3px; height:5px; transition:width .35s; }}
.tok-cnt   {{ font-size:.66rem; color:var(--muted2) !important; margin-top:.15rem; }}

/* ══ CUSTOMER NAV BAR ═══════════════════════════════════════ */
.cust-nav {{
  display:flex; gap:4px; padding:.35rem .4rem;
  background:var(--surface); border:1px solid var(--border);
  border-radius:14px; margin-bottom:.8rem; box-shadow:var(--card-sh);
}}
.cust-nav-item {{
  flex:1; text-align:center; padding:.48rem .3rem;
  border-radius:10px; cursor:pointer;
  font-size:.79rem; font-weight:700;
  color:var(--tab-idle-txt); background:transparent;
  border:none; transition:all .18s; position:relative;
  white-space:nowrap;
}}
.cust-nav-item.active {{
  background:var(--tab-act-bg); color:var(--tab-act-txt);
  box-shadow:0 2px 8px rgba(0,71,204,.22);
}}
.cust-nav-item:hover:not(.active) {{
  background:var(--primary-dim); color:var(--primary);
}}
.nav-notif {{
  position:absolute; top:2px; right:4px;
  background:#E53E3E; color:#fff; border-radius:10px;
  font-size:.58rem; font-weight:800; padding:.05rem .28rem;
  line-height:1.4; min-width:14px; text-align:center;
}}

/* ══ PAGE HEADER ══════════════════════════════════════════════ */
.page-header {{
  background:linear-gradient(135deg,var(--brand-grad1) 0%,var(--brand-grad2) 60%,var(--brand-grad3) 100%);
  border-radius:16px; padding:1.1rem 1.6rem;
  margin-bottom:.75rem; position:relative; overflow:hidden; box-shadow:var(--card-sh2);
}}
.page-header::after {{ content:''; position:absolute; top:-40px; right:-40px;
  width:180px; height:180px; border-radius:50%; background:rgba(255,255,255,.04); }}
.page-header::before {{ content:''; position:absolute; bottom:-30px; right:120px;
  width:130px; height:130px; border-radius:50%; background:rgba(255,200,0,.06); }}
.page-header h2 {{ color:#fff; margin:0; font-size:1.25rem; font-weight:900; letter-spacing:-.03em; }}
.page-header p  {{ color:rgba(255,255,255,.6); margin:.1rem 0 0; font-size:.8rem; }}

/* ══ ACCOUNT CARD ════════════════════════════════════════════ */
.acct-card {{
  background:linear-gradient(135deg,var(--card-grad1) 0%,var(--card-grad2) 60%,var(--card-grad3) 100%);
  border-radius:20px; padding:1.4rem 1.5rem;
  position:relative; overflow:hidden;
  box-shadow:0 8px 32px rgba(0,71,204,.22);
  border:1px solid rgba(255,255,255,.08);
}}
.acct-card::before {{ content:''; position:absolute; top:-40px; right:-40px;
  width:200px; height:200px; border-radius:50%; background:rgba(255,255,255,.06); }}
.acct-card::after  {{ content:''; position:absolute; bottom:-25px; left:25px;
  width:150px; height:150px; border-radius:50%; background:rgba(255,200,0,.06); }}
.acct-card-top {{ display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:1rem; }}
.acct-card-bank {{ font-size:.82rem; font-weight:900; color:rgba(255,255,255,.9); letter-spacing:.05em; text-transform:uppercase; }}
.acct-card-type {{
  font-size:.68rem; font-weight:700; color:rgba(255,255,255,.7);
  background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.2);
  border-radius:5px; padding:.12rem .44rem; text-transform:uppercase; letter-spacing:.06em;
}}
.acct-balance-lbl {{ font-size:.7rem; color:rgba(255,255,255,.5); font-weight:600; text-transform:uppercase; letter-spacing:.06em; }}
.acct-balance {{ font-size:2.1rem; font-weight:900; color:#fff; margin-bottom:.25rem; letter-spacing:-.04em; }}
.acct-card-bottom {{ display:flex; justify-content:space-between; align-items:flex-end; margin-top:.9rem; }}
.acct-num {{ font-size:.88rem; font-weight:700; color:rgba(255,255,255,.75); letter-spacing:.15em; font-family:monospace; }}
.acct-holder {{ font-size:.78rem; font-weight:700; color:rgba(255,255,255,.6); text-transform:uppercase; letter-spacing:.05em; }}

/* ══ QUICK ACTIONS GRID (single-layer) ═══════════════════════ */
.qa-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:.8rem; }}
.qa-btn-wrap {{ display:flex; flex-direction:column; align-items:center; gap:6px; }}
.qa-icon-only {{
  width:52px; height:52px; border-radius:16px;
  background:var(--primary-dim); margin:0 auto;
  display:flex; align-items:center; justify-content:center;
  transition:background .2s, transform .15s;
  box-shadow:var(--card-sh);
}}
.qa-icon-only svg {{ width:22px; height:22px; fill:var(--primary); transition:fill .2s; }}
.qa-icon-only.qa-active {{ background:var(--primary); transform:translateY(-2px); box-shadow:var(--card-sh2); }}
.qa-icon-only.qa-active svg {{ fill:#fff; }}
.qa-icon-only:hover {{ background:var(--primary); transform:translateY(-2px); }}
.qa-icon-only:hover svg {{ fill:#fff; }}

/* ══ ACTION PANELS ═══════════════════════════════════════════ */
.action-panel {{
  background:var(--ap-bg); border:1.5px solid var(--ap-bdr);
  border-radius:16px; padding:1.1rem 1.3rem; margin-bottom:.8rem;
  animation:fadeUp .25s ease; box-shadow:var(--card-sh);
}}
.action-panel-title {{
  font-size:.82rem; font-weight:800; color:var(--primary);
  text-transform:uppercase; letter-spacing:.07em; margin-bottom:.7rem;
  display:flex; align-items:center; gap:.5rem;
}}
.action-panel-title svg {{ width:16px; height:16px; fill:var(--primary); }}
.ap-success {{
  background:var(--success-bg); border:1.5px solid var(--success-bdr);
  border-radius:12px; padding:.8rem 1rem; margin-top:.5rem;
  font-size:.88rem; font-weight:700; color:var(--success);
  display:flex; align-items:center; gap:.5rem;
}}
.rate-row {{ display:flex; justify-content:space-between; align-items:center;
  padding:.5rem 0; border-bottom:1px solid var(--border); }}
.rate-row:last-child {{ border-bottom:none; }}
.rate-lbl {{ font-size:.84rem; font-weight:600; color:var(--text2); }}
.rate-val {{ font-size:.88rem; font-weight:800; color:var(--success); }}

/* ══ STAT STRIP ══════════════════════════════════════════════ */
.stat-strip {{ display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:.75rem; }}
.stat-cell {{
  background:var(--surface); border:1px solid var(--border);
  border-radius:13px; padding:.7rem .85rem; box-shadow:var(--card-sh); transition:all .18s;
}}
.stat-cell:hover {{ box-shadow:var(--card-sh2); transform:translateY(-2px); }}
.stat-lbl {{ font-size:.67rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.06em; margin-bottom:.2rem; }}
.stat-val {{ font-size:1.2rem; font-weight:900; color:var(--text); letter-spacing:-.02em; }}
.stat-sub {{ font-size:.69rem; color:var(--muted2); margin-top:.08rem; }}

/* ══ CREDIT GAUGE ════════════════════════════════════════════ */
.gauge-wrap {{
  background:var(--surface); border:1px solid var(--border);
  border-radius:16px; padding:.9rem 1rem;
  box-shadow:var(--card-sh); text-align:center; transition:box-shadow .2s;
  height:100%; display:flex; flex-direction:column; justify-content:center;
}}
.gauge-wrap:hover {{ box-shadow:var(--card-sh2); }}
.gauge-title {{ font-size:.7rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.07em; margin-bottom:.4rem; }}

/* ══ TRANSACTIONS ════════════════════════════════════════════ */
.txn-section {{ background:var(--surface); border:1px solid var(--border); border-radius:16px; padding:.9rem 1rem; box-shadow:var(--card-sh); }}
.txn-header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:.65rem; }}
.txn-title {{ font-size:.78rem; font-weight:800; color:var(--text); text-transform:uppercase; letter-spacing:.06em; }}
.txn-row {{
  display:flex; align-items:center; gap:.65rem;
  padding:.5rem .3rem; border-bottom:1px solid var(--border);
  transition:background .12s; border-radius:8px; margin:0 -.2rem;
}}
.txn-row:last-child {{ border-bottom:none; }}
.txn-row:hover {{ background:var(--surface2); }}
.txn-icon {{ width:34px; height:34px; border-radius:9px; display:flex; align-items:center; justify-content:center; flex-shrink:0; }}
.txn-icon svg {{ width:17px; height:17px; }}
.txn-name {{ font-size:.82rem; font-weight:700; color:var(--text); }}
.txn-date {{ font-size:.69rem; color:var(--muted2); }}
.txn-amount {{ margin-left:auto; font-size:.88rem; font-weight:800; white-space:nowrap; }}
.txn-badge {{ font-size:.64rem; font-weight:700; border-radius:4px; padding:.06rem .3rem; margin-left:.35rem; }}

/* ══ LOAN CARDS ══════════════════════════════════════════════ */
.loan-card {{
  background:var(--surface); border:1.5px solid var(--border);
  border-radius:15px; padding:.9rem 1.1rem;
  box-shadow:var(--card-sh); transition:all .2s; margin-bottom:.55rem;
}}
.loan-card:hover {{ box-shadow:var(--card-sh2); border-color:var(--border2); transform:translateY(-2px); }}
.loan-top {{ display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:.5rem; }}
.loan-id {{ font-size:.7rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }}
.loan-badge {{ font-size:.67rem; font-weight:700; border-radius:5px; padding:.13rem .45rem; }}
.loan-amount {{ font-size:1.35rem; font-weight:900; color:var(--text); margin-bottom:.1rem; letter-spacing:-.02em; }}
.loan-meta {{ font-size:.73rem; color:var(--muted2); }}
.loan-bar-wrap {{ background:var(--border); border-radius:4px; height:5px; margin-top:.55rem; }}
.loan-bar-fill {{ border-radius:4px; height:5px; background:linear-gradient(90deg,var(--primary),var(--primary2)); }}

/* ══ LOAN APPLICATION STATUS ═════════════════════════════════ */
.lapp-card {{
  background:var(--surface); border:1.5px solid var(--border);
  border-radius:14px; padding:.85rem 1rem; margin-bottom:.5rem;
  box-shadow:var(--card-sh); transition:all .18s;
}}
.lapp-card:hover {{ box-shadow:var(--card-sh2); }}
.lapp-header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:.45rem; }}
.lapp-id {{ font-size:.7rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }}
.lapp-badge {{ font-size:.68rem; font-weight:700; border-radius:6px; padding:.14rem .5rem; }}
.lapp-pending  {{ background:var(--warn-bg);    color:var(--warn);    border:1px solid var(--warn-bdr); }}
.lapp-approved {{ background:var(--success-bg); color:var(--success); border:1px solid var(--success-bdr); }}
.lapp-rejected {{ background:var(--danger-bg);  color:var(--danger);  border:1px solid var(--danger-bdr); }}
.lapp-amount {{ font-size:1.2rem; font-weight:900; color:var(--text); margin-bottom:.15rem; }}
.lapp-meta   {{ font-size:.73rem; color:var(--muted2); }}
.lapp-remark {{
  margin-top:.5rem; padding:.45rem .65rem;
  background:var(--surface2); border:1px solid var(--border);
  border-radius:9px; font-size:.79rem; color:var(--text2); font-style:italic;
}}
.lapp-notif {{
  background:linear-gradient(135deg,#E88B00,#B05800); color:#fff;
  border-radius:10px; padding:.6rem .9rem; font-size:.82rem; font-weight:700;
  display:flex; align-items:center; gap:.5rem; margin-bottom:.5rem;
  animation:pulse 2s ease-in-out infinite;
}}

/* ══ MESSAGING ═══════════════════════════════════════════════ */
.msg-thread {{
  background:var(--surface); border:1px solid var(--border);
  border-radius:14px; padding:.7rem .85rem; margin-bottom:.4rem;
  cursor:pointer; transition:all .15s; box-shadow:var(--card-sh);
}}
.msg-thread:hover {{ box-shadow:var(--card-sh2); border-color:var(--primary); }}
.msg-thread.unread {{ border-left:3px solid var(--primary); }}
.msg-thread-hdr {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:.22rem; }}
.msg-thread-from {{ font-size:.82rem; font-weight:700; color:var(--text); }}
.msg-thread-time {{ font-size:.67rem; color:var(--muted2); }}
.msg-thread-subj {{ font-size:.78rem; font-weight:600; color:var(--text2); margin-bottom:.1rem; }}
.msg-thread-prev {{ font-size:.73rem; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.msg-bubble-wrap {{ margin-bottom:.35rem; display:flex; flex-direction:column; }}
.msg-bubble {{
  max-width:78%; padding:.55rem .8rem; border-radius:14px;
  font-size:.84rem; line-height:1.5; color:var(--text);
}}
.msg-bubble.mine  {{ background:var(--msg-mine); align-self:flex-end; border-bottom-right-radius:4px; }}
.msg-bubble.other {{ background:var(--msg-other); align-self:flex-start; border-bottom-left-radius:4px;
  border:1px solid var(--border); }}
.msg-bubble-meta {{ font-size:.66rem; color:var(--muted2); margin-top:.1rem; }}
.msg-bubble-meta.mine  {{ text-align:right; }}
.msg-bubble-meta.other {{ text-align:left; }}
.compose-box {{
  background:var(--ap-bg); border:1.5px solid var(--ap-bdr);
  border-radius:14px; padding:.9rem 1rem; margin-top:.5rem;
  box-shadow:var(--card-sh);
}}

/* ══ AI ASSISTANT ════════════════════════════════════════════ */
.ai-panel {{ background:var(--surface); border:1.5px solid var(--border); border-radius:15px; padding:.9rem; box-shadow:var(--card-sh); }}
.ai-panel-title {{ font-size:.72rem; font-weight:700; color:var(--muted); text-transform:uppercase;
  letter-spacing:.08em; border-bottom:1px solid var(--border); padding-bottom:.45rem; margin-bottom:.6rem; }}
.sugg-btn .stButton>button {{
  background:var(--surface2) !important; border:1.5px solid var(--border) !important;
  color:var(--text2) !important; font-size:.81rem !important; text-align:left !important;
  border-radius:11px !important; padding:.45rem .7rem !important; width:100% !important;
  transition:all .18s !important; font-weight:600 !important;
}}
.sugg-btn .stButton>button:hover {{
  background:var(--primary-dim) !important; border-color:var(--primary) !important;
  transform:translateX(3px) !important; color:var(--primary) !important;
}}
.sugg-used {{
  background:var(--accent-bg); border:1.5px solid var(--accent-border);
  border-radius:11px; padding:.4rem .65rem; font-size:.81rem; color:var(--warn);
  font-weight:600; display:flex; align-items:center; justify-content:space-between; margin-bottom:.28rem;
}}
.sugg-badge {{
  font-size:.63rem; background:var(--accent-bg); color:var(--accent);
  border:1px solid var(--accent-border); border-radius:4px;
  padding:.02rem .3rem; font-weight:700; flex-shrink:0; margin-left:.3rem;
}}

/* ══ RESPONSE CARDS ══════════════════════════════════════════ */
.resp-card {{
  background:var(--surface); border-radius:15px;
  border:1px solid var(--border); padding:.8rem .95rem;
  margin-bottom:.45rem; box-shadow:var(--card-sh);
  transition:all .18s; position:relative; animation:fadeUp .3s ease;
}}
.resp-card:hover {{ box-shadow:var(--card-sh2); transform:translateY(-1px); border-color:var(--border2); }}
.resp-card::before {{
  content:''; position:absolute; left:0; top:12px; bottom:12px;
  width:3px; background:linear-gradient(to bottom,var(--primary),var(--primary2));
  border-radius:0 3px 3px 0;
}}
.resp-q    {{ font-weight:800; color:var(--text); font-size:.84rem; margin-bottom:.3rem; padding-left:.5rem; }}
.resp-body {{ color:var(--text); font-size:.87rem; line-height:1.6; padding-left:.5rem; }}
.resp-meta {{ margin-top:.45rem; padding-left:.5rem; display:flex; flex-wrap:wrap; gap:5px; }}
.pill {{ border-radius:20px; padding:.16rem .6rem; font-size:.7rem; font-weight:700; display:inline-block; letter-spacing:.02em; }}
.p-agent {{ background:var(--pill-a-bg); color:var(--pill-a-txt); }}
.p-intent {{ background:var(--accent-bg); color:var(--accent); }}
.p-cache  {{ background:var(--success-bg); color:var(--success); border:1px solid var(--success-bdr); }}
.p-mcp    {{ background:var(--mcp-bg); color:var(--mcp); border:1px solid var(--mcp-bdr); }}
.p-time   {{ background:var(--surface2); color:var(--muted); }}
.deny-card {{ background:var(--danger-bg); border:1.5px solid var(--danger-bdr); border-radius:15px; padding:.8rem 1rem; margin-bottom:.45rem; }}
.deny-title {{ font-weight:800; color:var(--danger); margin-bottom:.22rem; font-size:.87rem; }}
.deny-body  {{ color:var(--text); font-size:.85rem; }}
.limit-card {{ background:var(--warn-bg); border:1.5px solid var(--warn-bdr); border-radius:15px; padding:.8rem 1rem; margin-bottom:.45rem; }}
.limit-title {{ font-weight:800; color:var(--warn); margin-bottom:.2rem; font-size:.87rem; }}
.limit-body  {{ color:var(--text); font-size:.85rem; }}
.limit-banner {{ background:var(--warn-bg); border:1.5px solid var(--warn-bdr); border-radius:11px; padding:.65rem .95rem; text-align:center; font-size:.87rem; font-weight:700; color:var(--warn); margin-bottom:.45rem; }}

/* ══ MCP TRACE ═══════════════════════════════════════════════ */
.mcp-msg {{ background:var(--mcp-bg); border-left:3px solid var(--mcp); border-radius:0 9px 9px 0;
  padding:.35rem .65rem; margin-bottom:.25rem; font-size:.75rem; transition:border-color .15s; }}
.mcp-msg:hover {{ border-left-color:var(--primary); }}
.mcp-sender {{ font-weight:700; color:var(--mcp); }}
.mcp-type {{ font-size:.66rem; background:var(--mcp-bdr); color:var(--mcp); border-radius:3px; padding:.02rem .25rem; margin-left:.25rem; }}
.mcp-pay {{ color:var(--text2); margin-top:.06rem; }}
.mcp-resp {{ border-left-color:var(--success) !important; background:var(--success-bg) !important; }}
.mcp-resp .mcp-sender {{ color:var(--success) !important; }}

/* ══ ADMIN ═══════════════════════════════════════════════════ */
.admin-card {{ background:var(--surface); border:1px solid var(--border); border-radius:15px; padding:.9rem 1.1rem; margin-bottom:.6rem; box-shadow:var(--card-sh); transition:box-shadow .18s; }}
.admin-card:hover {{ box-shadow:var(--card-sh2); }}
.admin-card h4 {{ margin:0 0 .5rem; color:var(--text); font-weight:800; font-size:.93rem; }}
.sn-table {{ width:100%; border-collapse:collapse; font-size:.81rem; }}
.sn-table th {{ background:var(--primary); color:#fff; padding:.4rem .7rem; text-align:left; font-weight:700; font-size:.74rem; text-transform:uppercase; letter-spacing:.05em; }}
.sn-table td {{ padding:.34rem .7rem; border-bottom:1px solid var(--border); color:var(--text); }}
.sn-table tr:last-child td {{ border-bottom:none; }}
.sn-table tr:hover td {{ background:var(--primary-dim); transition:background .1s; }}
.proc-card {{ background:var(--surface); border:1px solid var(--border); border-radius:11px; padding:.6rem .85rem; margin-bottom:.35rem; box-shadow:var(--card-sh); transition:all .15s; }}
.proc-card:hover {{ box-shadow:var(--card-sh2); border-color:var(--border2); transform:translateX(2px); }}
.proc-lbl {{ font-weight:700; color:var(--primary); font-size:.83rem; }}
.proc-meta {{ color:var(--muted2); font-size:.71rem; margin-top:.06rem; }}
.spill {{ display:inline-block; border-radius:6px; padding:.11rem .45rem; font-size:.69rem; font-weight:700; margin-right:.25rem; }}
.sp-g {{ background:var(--success-bg); color:var(--success); }}
.sp-b {{ background:var(--primary-dim); color:var(--primary); }}
.sp-y {{ background:var(--warn-bg); color:var(--warn); }}
.redis-card {{ background:linear-gradient(135deg,var(--brand-grad1),var(--brand-grad2)); border:1px solid var(--border); border-radius:13px; padding:.7rem .9rem; margin-bottom:.65rem; }}
.redis-inner {{ display:flex; flex-wrap:wrap; gap:.4rem; align-items:center; }}
.redis-title {{ font-weight:900; font-size:.86rem; color:#fff; margin-right:.35rem; }}
.rbadge {{ border-radius:6px; padding:.14rem .48rem; font-size:.71rem; font-weight:700; border:1px solid rgba(255,255,255,.1); }}
.rb-g {{ background:rgba(52,211,153,.15); color:#34D399; }}
.rb-r {{ background:rgba(248,113,113,.15); color:#F87171; }}
.rb-i {{ background:rgba(255,255,255,.08); color:rgba(255,255,255,.65); }}

/* ══ REPORTS (manager) ═══════════════════════════════════════ */
.report-kpi {{ background:var(--surface); border:1.5px solid var(--border); border-radius:14px;
  padding:.85rem 1rem; box-shadow:var(--card-sh); transition:all .18s; }}
.report-kpi:hover {{ box-shadow:var(--card-sh2); transform:translateY(-2px); }}
.report-kpi-lbl {{ font-size:.68rem; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.06em; margin-bottom:.2rem; }}
.report-kpi-val {{ font-size:1.5rem; font-weight:900; color:var(--text); }}
.report-kpi-sub {{ font-size:.71rem; color:var(--muted2); margin-top:.1rem; }}
</style>""", unsafe_allow_html=True)

# ── SVG icon library ────────────────────────────────────────────
ICO = {
    "vault":   '<svg viewBox="0 0 24 24"><path d="M18 2H6C4.9 2 4 2.9 4 4v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 18H6V4h12v16zm-6-3c-1.66 0-3-1.34-3-3s1.34-3 3-3 3 1.34 3 3-1.34 3-3 3zm0-4c-.55 0-1 .45-1 1s.45 1 1 1 1-.45 1-1-.45-1-1-1zm3-5H9V6h6v2z"/></svg>',
    "send":    '<svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>',
    "pay":     '<svg viewBox="0 0 24 24"><path d="M20 4H4c-1.11 0-1.99.89-1.99 2L2 18c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V6c0-1.11-.89-2-2-2zm0 14H4v-6h16v6zm0-10H4V6h16v2z"/></svg>',
    "invest":  '<svg viewBox="0 0 24 24"><path d="M3.5 18.49l6-6.01 4 4L22 6.92l-1.41-1.41-7.09 7.97-4-4L2 16.99z"/></svg>',
    "stmt":    '<svg viewBox="0 0 24 24"><path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/></svg>',
    "loan":    '<svg viewBox="0 0 24 24"><path d="M11.8 10.9c-2.27-.59-3-1.2-3-2.15 0-1.09 1.01-1.85 2.7-1.85 1.78 0 2.44.85 2.5 2.1h2.21c-.07-1.72-1.12-3.3-3.21-3.81V3h-3v2.16c-1.94.42-3.5 1.68-3.5 3.61 0 2.31 1.91 3.46 4.7 4.13 2.5.6 3 1.48 3 2.41 0 .69-.49 1.79-2.7 1.79-2.06 0-2.87-.92-2.98-2.1H8.1c.12 2.19 1.76 3.42 3.7 3.83V21h3v-2.15c1.95-.37 3.5-1.5 3.5-3.55 0-2.84-2.43-3.81-4.7-4.4z"/></svg>',
    "txn":     '<svg viewBox="0 0 24 24"><path d="M7 15V9H5v6H2l4 4 4-4H7zm10-8h-3V5l-4 4 4 4v-2h3v6h2V9h3l-4-4z"/></svg>',
    "shield":  '<svg viewBox="0 0 24 24"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/></svg>',
    "ai":      '<svg viewBox="0 0 24 24"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>',
    "check":   '<svg viewBox="0 0 24 24"><path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/></svg>',
    "purchase":'<svg viewBox="0 0 24 24"><path d="M7 18c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45c-.16.28-.25.61-.25.96C5 16.1 6.9 18 9 18h12v-2H9.42c-.14 0-.25-.11-.25-.25l.03-.12.9-1.63H19c.75 0 1.41-.41 1.75-1.03l3.58-6.49A1 1 0 0 0 23.43 5H5.21l-.94-2H1zm16 16c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z"/></svg>',
    "transfer":'<svg viewBox="0 0 24 24"><path d="M7 15V9H5v6H2l4 4 4-4H7zm10-8h-3V5l-4 4 4 4v-2h3v6h2V9h3l-4-4z"/></svg>',
    "bell":    '<svg viewBox="0 0 24 24"><path d="M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.64-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.63 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z"/></svg>',
    "chat":    '<svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg>',
    "apply":   '<svg viewBox="0 0 24 24"><path d="M19 3h-4.18C14.4 1.84 13.3 1 12 1c-1.3 0-2.4.84-2.82 2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-7 0c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm2 14H7v-2h7v2zm3-4H7v-2h10v2zm0-4H7V7h10v2z"/></svg>',
}

def ico(key, size=18, fill=None):
    svg = ICO.get(key, '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>')
    f = f"fill:{fill};" if fill else ""
    return svg.replace("<svg ", f'<svg style="width:{size}px;height:{size}px;{f}" ')


# ── Constants ────────────────────────────────────────────────────
INTENT_LABELS = {
    "loan_check":        "Loan Eligibility",
    "transaction_issue": "Transaction Issue",
    "fraud_check":       "Fraud Detection",
    "compliance_check":  "Compliance Check",
    "general_query":     "General Support",
}
SUGGESTIONS = [
    "Am I eligible for a personal loan?",
    "Why was my last transaction blocked?",
    "Is there suspicious activity on my account?",
    "Is my account compliant with banking regulations?",
    "How do I increase my transfer limit?",
]
FD_RATES = [
    ("7 – 29 days",      "3.50%"), ("30 – 90 days",    "5.25%"),
    ("91 – 180 days",    "6.00%"), ("181 days – 1 yr",  "6.75%"),
    ("1 – 2 years",      "7.10%"), ("2 – 3 years",      "7.25%"),
    ("3 – 5 years",      "7.00%"), ("5 – 10 years",     "6.50%"),
]
BILLERS = ["Electricity Board", "Water Supply", "Gas Agency",
           "Telephone / Broadband", "DTH / Cable TV", "Insurance Premium", "Credit Card", "Municipal Tax"]
LOAN_PURPOSES = ["Home Purchase", "Home Renovation", "Personal / Medical Emergency",
                 "Education", "Vehicle Purchase", "Business Expansion",
                 "Debt Consolidation", "Travel", "Wedding", "Other"]
LOAN_TENURES = [12, 24, 36, 48, 60, 84, 120, 180, 240]


# ── Daily limit helpers ──────────────────────────────────────────
def _dk(u): return f"{u}:{date.today().isoformat()}"
def _today(u): return st.session_state.daily_counts.get(_dk(u), 0)
def _inc(u):
    k = _dk(u); st.session_state.daily_counts[k] = st.session_state.daily_counts.get(k, 0) + 1
def _ok(u): return _today(u) < DAILY_LIMIT
def _reset_one(u):
    k = _dk(u)
    if k in st.session_state.daily_counts: del st.session_state.daily_counts[k]
def _reset_all():
    tod = date.today().isoformat()
    for k in [k for k in st.session_state.daily_counts if tod in k]:
        del st.session_state.daily_counts[k]


# ── Data helpers ─────────────────────────────────────────────────
@st.cache_data(ttl=60)
def _load_customers():
    try: return pd.read_csv(C_PATH)
    except: return pd.DataFrame()

@st.cache_data(ttl=60)
def _load_txns():
    try: return pd.read_csv(T_PATH)
    except: return pd.DataFrame()

@st.cache_data(ttl=60)
def _load_loans():
    try: return pd.read_csv(L_PATH)
    except: return pd.DataFrame()

def _customer_row(cid):
    df = _load_customers(); r = df[df["customer_id"] == cid]
    return r.iloc[0] if not r.empty else None

def _balance(cid, income):
    base = income * 2.8
    txns = _load_txns()
    if not txns.empty:
        ct = txns[(txns["customer_id"] == cid) & (txns["status"] == "completed")]
        base -= ct["amount"].sum()
    return max(base, 5000)

def _credit_label(score):
    if score >= 750: return "Excellent", "#00875A"
    if score >= 700: return "Good",      "#007A4C"
    if score >= 650: return "Fair",      "#E88B00"
    if score >= 600: return "Average",   "#B05800"
    return "Poor", "#C9190B"

def _mask_acct(acct): s = str(acct); return "•••• " + s[-4:]

def _fmt_rs(amt):
    if amt >= 100000: return f"₹{amt/100000:.1f}L"
    if amt >= 1000:   return f"₹{amt/1000:.1f}K"
    return f"₹{amt:,.0f}"


# ── Loan Applications (JSON persistence) ────────────────────────
def _load_loan_apps():
    try:
        if os.path.exists(LOAN_APPS_PATH):
            with open(LOAN_APPS_PATH) as f:
                return json.load(f)
    except: pass
    return []

def _save_loan_apps(apps):
    try:
        os.makedirs(os.path.dirname(LOAN_APPS_PATH), exist_ok=True)
        with open(LOAN_APPS_PATH, "w") as f:
            json.dump(apps, f, default=str, indent=2)
    except: pass

def _next_loan_app_id():
    apps = _load_loan_apps()
    if not apps: return "LA-0001"
    nums = [int(a["id"].split("-")[1]) for a in apps if "-" in a.get("id","")]
    return f"LA-{max(nums)+1:04d}" if nums else "LA-0001"


# ── Messages (JSON persistence) ─────────────────────────────────
def _load_messages():
    try:
        if os.path.exists(MESSAGES_PATH):
            with open(MESSAGES_PATH) as f:
                return json.load(f)
    except: pass
    return []

def _save_messages(msgs):
    try:
        os.makedirs(os.path.dirname(MESSAGES_PATH), exist_ok=True)
        with open(MESSAGES_PATH, "w") as f:
            json.dump(msgs, f, default=str, indent=2)
    except: pass

def _next_msg_id():
    msgs = _load_messages()
    if not msgs: return "MSG-0001"
    nums = [int(m["id"].split("-")[1]) for m in msgs if "-" in m.get("id","")]
    return f"MSG-{max(nums)+1:04d}" if nums else "MSG-0001"

def _unread_for(username, role):
    msgs = _load_messages()
    if role in STAFF_ROLES:
        return sum(1 for m in msgs if m.get("to_role") == "staff" and not m.get("read_staff", False))
    return sum(1 for m in msgs if m.get("to") == username and not m.get("read_customer", False))

def _pending_loan_count():
    return sum(1 for a in _load_loan_apps() if a.get("status") == "pending")


# ── Theme slide toggle ───────────────────────────────────────────
def _theme_toggle(key_sfx="sidebar"):
    lbl = "Dark mode"
    val = st.toggle(lbl, value=IS_DARK, key=f"tog_{key_sfx}")
    if val != IS_DARK:
        st.session_state.theme = "dark" if val else "light"
        st.rerun()


# ════════════════════════════════════════════════════════════════
#  LOGIN PAGE
# ════════════════════════════════════════════════════════════════
def show_login():
    _, tr = st.columns([10, 2])
    with tr:
        _theme_toggle("login")

    left, right = st.columns([4, 6])

    with left:
        st.markdown(f"""
<div class="login-brand">
  <div class="brand-blob1"></div><div class="brand-blob2"></div><div class="brand-blob3"></div>
  <div class="brand-logo">
    <div class="brand-logo-icon">{ico("vault",26)}</div>
    <div class="brand-logo-text">Vault<span>IQ</span></div>
  </div>
  <div class="brand-headline">Banking<br>Intelligence,<br>Redefined.</div>
  <div class="brand-sub">An AI-powered banking portal that understands your finances and responds in real time.</div>
  <div class="brand-feat"><div class="brand-feat-dot">{ico("ai",14)}</div>Agentic AI with multi-step planning</div>
  <div class="brand-feat"><div class="brand-feat-dot">{ico("shield",14)}</div>MCP inter-agent communication</div>
  <div class="brand-feat"><div class="brand-feat-dot">{ico("loan",14)}</div>Loan eligibility in seconds</div>
  <div class="brand-feat"><div class="brand-feat-dot">{ico("txn",14)}</div>Real-time transaction intelligence</div>
  <div class="brand-badges">
    <div class="brand-badge">256-bit SSL</div>
    <div class="brand-badge">RBI Compliant</div>
    <div class="brand-badge">ISO 27001</div>
    <div class="brand-badge">FDIC Insured</div>
  </div>
</div>""", unsafe_allow_html=True)

    with right:
        st.markdown("""
<div class="login-welcome">
  <h2>Welcome back</h2>
  <p>Sign in to your VaultIQ account to continue</p>
</div>""", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            if st.button("Customer", key="t_cust", use_container_width=True,
                         type="primary" if st.session_state.login_tab == "customer" else "secondary"):
                st.session_state.login_tab    = "customer"
                st.session_state.captcha_code = generate_captcha(); st.rerun()
        with c2:
            if st.button("Staff / Admin", key="t_admin", use_container_width=True,
                         type="primary" if st.session_state.login_tab == "admin" else "secondary"):
                st.session_state.login_tab    = "admin"
                st.session_state.captcha_code = generate_captcha(); st.rerun()

        is_admin = st.session_state.login_tab == "admin"
        portal   = "STAFF PORTAL" if is_admin else "CUSTOMER PORTAL"
        st.markdown(f'<div style="text-align:center;font-size:.67rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted2);margin:.5rem 0 .9rem;padding-bottom:.5rem;border-bottom:1px solid var(--border);">{portal}</div>', unsafe_allow_html=True)

        username = st.text_input("Username", placeholder="Staff username" if is_admin else "e.g. arjun", key="lu")

        pw_c, eye_c = st.columns([6, 1])
        with pw_c:
            password = st.text_input("Password", type="text" if st.session_state.show_password else "password",
                                     placeholder="Enter password", key="lp")
        with eye_c:
            st.markdown("<div style='padding-top:1.55rem'>", unsafe_allow_html=True)
            if st.button("Show" if not st.session_state.show_password else "Hide", key="eye"):
                st.session_state.show_password = not st.session_state.show_password; st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div style="font-size:.77rem;font-weight:700;color:var(--muted);margin:.4rem 0 .25rem;">Security Verification</div>', unsafe_allow_html=True)
        cc, rc = st.columns([3, 1])
        with cc:
            st.markdown(captcha_html(st.session_state.captcha_code), unsafe_allow_html=True)
        with rc:
            st.markdown("<div style='padding-top:.15rem'>", unsafe_allow_html=True)
            if st.button("New", key="rcap"):
                st.session_state.captcha_code = generate_captcha(); st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)
        cap_in = st.text_input("Enter code", placeholder="Type characters above", key="lcap")

        if st.button("Sign In to VaultIQ", type="primary", use_container_width=True):
            if not username or not password:
                st.error("Username and password are required.")
            elif not cap_in:
                st.warning("Please complete the security verification.")
            elif not verify_captcha(cap_in, st.session_state.captcha_code):
                st.error("Incorrect verification code — please try again.")
                st.session_state.captcha_code = generate_captcha(); st.rerun()
            else:
                user = login(username.strip(), password.strip())
                if user is None:
                    log_login(username, success=False)
                    st.error("Invalid username or password.")
                    st.session_state.captcha_code = generate_captcha(); st.rerun()
                elif is_admin and user["role"] not in STAFF_ROLES:
                    st.error("Customer credentials cannot access the Staff portal.")
                    st.session_state.captcha_code = generate_captcha(); st.rerun()
                elif not is_admin and user["role"] in STAFF_ROLES:
                    st.error("Staff credentials detected — please use Staff / Admin tab.")
                    st.session_state.captcha_code = generate_captcha(); st.rerun()
                else:
                    st.session_state.logged_in_user = user
                    st.session_state.history        = []
                    st.session_state.used_chips     = []
                    st.session_state.active_action  = None
                    st.session_state.cust_tab       = "overview"
                    log_login(username, success=True, role=user["role"])
                    st.rerun()

        st.divider()
        if not is_admin:
            st.markdown('<div style="font-size:.7rem;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.07em;margin-bottom:.35rem;">Demo Customer Accounts</div>', unsafe_allow_html=True)
            st.markdown("""
<div class="demo-grid">
  <div class="demo-item"><strong>arjun</strong> / arjun123<br>Arjun Das · Mumbai</div>
  <div class="demo-item"><strong>rahul</strong> / rahul123<br>Rahul Sharma · Chennai</div>
  <div class="demo-item"><strong>anita</strong> / anita123<br>Anita Patel · Hyderabad</div>
  <div class="demo-item"><strong>vikram</strong> / vikram123<br>Vikram Singh · Mumbai</div>
  <div class="demo-item"><strong>priya</strong> / priya123<br>Priya Menon · Bangalore</div>
</div>""", unsafe_allow_html=True)
        else:
            st.markdown('<div style="font-size:.7rem;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.07em;margin-bottom:.35rem;">Staff Credentials</div>', unsafe_allow_html=True)
            st.markdown("""
<div class="demo-grid">
  <div class="demo-item"><strong>admin</strong> / admin123<br>System Administrator</div>
  <div class="demo-item"><strong>manager</strong> / manager123<br>Business Manager</div>
  <div class="demo-item"><strong>developer</strong> / dev123<br>Platform Engineer</div>
</div>""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════
#  CUSTOMER PORTAL
# ════════════════════════════════════════════════════════════════
def show_customer():
    user     = st.session_state.logged_in_user
    cid      = user["customer_id"]
    username = user["username"]
    name     = user["name"]

    crow      = _customer_row(cid)
    income    = int(crow["income"])          if crow is not None else 30000
    credit    = int(crow["credit_score"])    if crow is not None else 650
    n_loans   = int(crow["existing_loans"])  if crow is not None else 0
    acct_no   = str(crow["account_number"])  if crow is not None else "0000000000"
    branch    = str(crow.get("branch", "—")) if crow is not None else "—"
    balance   = _balance(cid, income)
    score_lbl, score_col = _credit_label(credit)
    live_today = _today(username)
    pct        = min(100, int(live_today / DAILY_LIMIT * 100))
    bar_col    = "#F87171" if live_today >= DAILY_LIMIT else "#34D399"
    acc_type   = "Current" if income >= 40000 else "Savings"

    txns_df   = _load_txns()
    my_txns   = txns_df[txns_df["customer_id"] == cid] if not txns_df.empty else pd.DataFrame()
    loans_df  = _load_loans()
    my_loans  = loans_df[loans_df["customer_id"] == cid] if not loans_df.empty else pd.DataFrame()
    n_txns    = len(my_txns)
    n_block   = len(my_txns[my_txns["status"] == "blocked"]) if not my_txns.empty else 0
    total_loan = my_loans["amount"].sum() if not my_loans.empty else 0

    unread_msgs  = _unread_for(username, "customer")
    my_apps      = [a for a in _load_loan_apps() if a.get("username") == username]
    pending_apps = [a for a in my_apps if a.get("status") == "pending"]
    resolved_new = [a for a in my_apps if a.get("status") in ("approved","rejected") and not a.get("customer_seen", False)]

    # ── Sidebar ──────────────────────────────────────────────
    with st.sidebar:
        st.markdown(f"""
<div class="sb-brand">
  <div class="sb-brand-icon">{ico("vault",18)}</div>
  <div class="sb-brand-name">Vault<span>IQ</span></div>
</div>""", unsafe_allow_html=True)
        st.markdown(f"""
<div class="sb-card">
  <div class="sb-avatar">{name[0].upper()}</div>
  <div class="sb-name">{name}</div>
  <div class="sb-row"><span class="sb-lbl">Account</span><span class="sb-val">{_mask_acct(acct_no)}</span></div>
  <div class="sb-row"><span class="sb-lbl">Branch</span><span class="sb-val">{branch}</span></div>
  <div class="sb-row"><span class="sb-lbl">Balance</span><span class="sb-val">{_fmt_rs(balance)}</span></div>
  <div class="sb-row"><span class="sb-lbl">Type</span><span class="sb-val">{acc_type}</span></div>
</div>""", unsafe_allow_html=True)
        st.markdown(f"""
<div class="tok-wrap">
  <div class="tok-lbl">AI Query Allowance</div>
  <div class="tok-track"><div class="tok-fill" style="width:{pct}%;background:{bar_col};"></div></div>
  <div class="tok-cnt">{live_today} / {DAILY_LIMIT} used today</div>
</div>""", unsafe_allow_html=True)
        st.divider()
        _theme_toggle("cust")
        st.divider()
        if live_today >= DAILY_LIMIT:
            st.warning("Daily AI limit reached")
        if st.button("Sign Out", use_container_width=True, key="cust_signout"):
            log_logout(username)
            st.session_state.logged_in_user = None
            st.session_state.history = []
            st.session_state.active_action = None
            st.rerun()

    # ── Page header ──────────────────────────────────────────
    st.markdown(f"""
<div class="page-header">
  <h2>Hello, {name.split()[0]}</h2>
  <p>VaultIQ Intelligent Banking Portal &nbsp;·&nbsp; {date.today().strftime("%B %d, %Y")}</p>
</div>""", unsafe_allow_html=True)

    # ── Custom Nav Bar ────────────────────────────────────────
    msg_badge   = f'<span class="nav-notif">{unread_msgs}</span>' if unread_msgs > 0 else ""
    loan_badge  = f'<span class="nav-notif">{len(resolved_new)}</span>' if resolved_new else ""

    nav_tabs = [
        ("overview",     "🏠 Overview",       ""),
        ("ai",           "🤖 AI Assistant",   ""),
        ("loans",        "💰 Loans",          loan_badge),
        ("transactions", "📊 Transactions",   ""),
        ("messages",     "💬 Messages",       msg_badge),
    ]

    cols = st.columns(len(nav_tabs))
    for i, (tab_key, tab_lbl, badge) in enumerate(nav_tabs):
        with cols[i]:
            is_active = st.session_state.cust_tab == tab_key
            lbl_show  = tab_lbl + (" 🔴" if badge and not is_active else "")
            if st.button(lbl_show, key=f"nav_{tab_key}", use_container_width=True,
                         type="primary" if is_active else "secondary"):
                st.session_state.cust_tab    = tab_key
                st.session_state.active_action = None
                st.rerun()

    # ── Tab content ──────────────────────────────────────────
    active_tab = st.session_state.cust_tab

    if active_tab == "overview":
        _tab_overview_customer(cid, income, credit, balance, acct_no, acc_type, name,
                               n_txns, n_block, n_loans, total_loan, score_lbl, score_col, my_txns,
                               username, live_today)

    elif active_tab == "ai":
        _tab_ai_assistant(cid, username, live_today)

    elif active_tab == "loans":
        _tab_loans_customer(cid, username, name, income, credit, n_loans, total_loan, my_loans, balance, crow)

    elif active_tab == "transactions":
        _tab_transactions_customer(my_txns, username)

    elif active_tab == "messages":
        _tab_messages_customer(username, name)


# ════════════════════════════════════════════════════════════════
#  CUSTOMER TABS
# ════════════════════════════════════════════════════════════════
def _tab_overview_customer(cid, income, credit, balance, acct_no, acc_type, name,
                           n_txns, n_block, n_loans, total_loan, score_lbl, score_col, my_txns,
                           username, live_today):
    # Row 1: Account card + Credit gauge
    col_card, col_gap, col_gauge = st.columns([1.3, 0.05, 0.85])

    with col_card:
        st.markdown(f"""
<div class="acct-card">
  <div class="acct-card-top">
    <div class="acct-card-bank">VaultIQ</div>
    <div class="acct-card-type">{acc_type}</div>
  </div>
  <div class="acct-balance-lbl">Available Balance</div>
  <div class="acct-balance">₹{balance:,.0f}</div>
  <div class="acct-card-bottom">
    <div class="acct-num">{_mask_acct(acct_no)}</div>
    <div class="acct-holder">{name}</div>
  </div>
</div>""", unsafe_allow_html=True)

    with col_gauge:
        pct_arc = (credit - 300) / (900 - 300)
        angle   = -220 + pct_arc * 260
        r = 50; cx = 65; cy = 65
        lx1 = cx + r * math.cos(math.radians(-220))
        ly1 = cy + r * math.sin(math.radians(-220))
        lx2 = cx + r * math.cos(math.radians(angle))
        ly2 = cy + r * math.sin(math.radians(angle))
        bx2 = cx + r * math.cos(math.radians(40))
        by2 = cy + r * math.sin(math.radians(40))
        large = 1 if (angle + 220) > 180 else 0
        st.markdown(f"""
<div class="gauge-wrap">
  <div class="gauge-title">Credit Score</div>
  <svg viewBox="0 0 130 95" style="width:100%;max-width:155px;display:block;margin:0 auto;">
    <path d="M {lx1:.1f} {ly1:.1f} A {r} {r} 0 1 1 {bx2:.1f} {by2:.1f}"
          fill="none" stroke="var(--border2)" stroke-width="9" stroke-linecap="round"/>
    <path d="M {lx1:.1f} {ly1:.1f} A {r} {r} 0 {large} 1 {lx2:.1f} {ly2:.1f}"
          fill="none" stroke="{score_col}" stroke-width="9" stroke-linecap="round"/>
    <text x="{cx}" y="{cy+5}" text-anchor="middle" font-size="17" font-weight="900" fill="var(--text)">{credit}</text>
    <text x="{cx}" y="{cy+18}" text-anchor="middle" font-size="8.5" fill="var(--muted)">{score_lbl.upper()}</text>
  </svg>
</div>""", unsafe_allow_html=True)

    st.markdown("<div style='height:.5rem'></div>", unsafe_allow_html=True)

    # Row 2: Stat strip
    st.markdown(f"""
<div class="stat-strip">
  <div class="stat-cell">
    <div class="stat-lbl">Monthly Income</div>
    <div class="stat-val">{_fmt_rs(income)}</div>
    <div class="stat-sub">per month</div>
  </div>
  <div class="stat-cell">
    <div class="stat-lbl">Transactions</div>
    <div class="stat-val">{n_txns}</div>
    <div class="stat-sub">{n_block} blocked</div>
  </div>
  <div class="stat-cell">
    <div class="stat-lbl">Active Loans</div>
    <div class="stat-val">{n_loans}</div>
    <div class="stat-sub">{_fmt_rs(total_loan) if total_loan else "None"} outstanding</div>
  </div>
</div>""", unsafe_allow_html=True)

    # Row 3: Quick Actions — icon only + single button
    st.markdown('<div style="font-size:.72rem;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.07em;margin-bottom:.5rem;">Quick Actions</div>', unsafe_allow_html=True)
    active = st.session_state.active_action
    qa1, qa2, qa3, qa4 = st.columns(4)

    for col, key, icon_key, label in [
        (qa1, "transfer",  "send",   "💸 Transfer"),
        (qa2, "pay",       "pay",    "📋 Pay Bills"),
        (qa3, "invest",    "invest", "📈 Invest"),
        (qa4, "statement", "stmt",   "📄 Statement"),
    ]:
        with col:
            is_a = active == key
            act_cls = "qa-active" if is_a else ""
            st.markdown(f'<div class="qa-icon-only {act_cls}">{ico(icon_key, 22)}</div>', unsafe_allow_html=True)
            if st.button(label, key=f"qa_{key[:3]}", use_container_width=True,
                         type="primary" if is_a else "secondary"):
                st.session_state.active_action = None if is_a else key
                st.rerun()

    # Action panels
    if active == "transfer":
        _panel_transfer(cid, username, balance)
    elif active == "pay":
        _panel_pay(cid, username, balance)
    elif active == "invest":
        _panel_invest(credit)
    elif active == "statement":
        _panel_statement(my_txns)

    # Recent transactions
    st.markdown("<div style='height:.3rem'></div>", unsafe_allow_html=True)
    if not my_txns.empty and active != "statement":
        _render_txn_list(my_txns)


def _tab_ai_assistant(cid, username, live_today):
    lcol, rcol = st.columns([1, 2.5])
    with lcol:
        st.markdown('<div class="ai-panel">', unsafe_allow_html=True)
        st.markdown('<div class="ai-panel-title">Suggested Questions</div>', unsafe_allow_html=True)
        for i, chip in enumerate(SUGGESTIONS):
            if chip in st.session_state.used_chips:
                short = chip[:40] + "…" if len(chip) > 43 else chip
                st.markdown(f'<div class="sugg-used">{short}<span class="sugg-badge">asked</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="sugg-btn">', unsafe_allow_html=True)
                if st.button(chip, key=f"chip_{i}", use_container_width=True):
                    st.session_state.used_chips.append(chip)
                    st.session_state.submit_query = chip; st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with rcol:
        if st.session_state.history:
            for item in st.session_state.history: _render_resp(item)
        else:
            st.markdown('<div style="color:var(--muted2);text-align:center;padding:2rem 0;font-size:.9rem;">Ask anything about your account — powered by VaultIQ AI</div>', unsafe_allow_html=True)

        if live_today >= DAILY_LIMIT:
            st.markdown('<div class="limit-banner">Daily AI query limit reached. Resets at midnight.</div>', unsafe_allow_html=True)
        else:
            with st.form("qf", clear_on_submit=True):
                qc, bc = st.columns([8, 1])
                with qc:
                    query = st.text_input("", placeholder="Ask anything about your account…",
                                          label_visibility="collapsed", key="qi")
                with bc:
                    submitted = st.form_submit_button("Send", type="primary", use_container_width=True)
            if submitted and query.strip():
                _pipeline(query.strip(), cid, username); st.rerun()

    if st.session_state.submit_query:
        q = st.session_state.submit_query; st.session_state.submit_query = ""
        _pipeline(q, cid, username); st.rerun()


def _tab_loans_customer(cid, username, name, income, credit, n_loans, total_loan, my_loans, balance, crow):
    my_apps = [a for a in _load_loan_apps() if a.get("username") == username]

    # Show loan decision notifications
    new_decisions = [a for a in my_apps if a.get("status") in ("approved","rejected") and not a.get("customer_seen", False)]
    if new_decisions:
        for app in new_decisions:
            if app["status"] == "approved":
                st.success(f"🎉 Your loan application **{app['id']}** for ₹{app['amount']:,} has been **APPROVED**! "
                           f"Remarks: {app.get('remarks', 'Congratulations!')}")
            else:
                st.error(f"❌ Your loan application **{app['id']}** for ₹{app['amount']:,} was **REJECTED**. "
                         f"Reason: {app.get('remarks', 'Does not meet current eligibility criteria.')}")
        # Mark as seen
        all_apps = _load_loan_apps()
        for app in all_apps:
            if app.get("username") == username and app.get("status") in ("approved","rejected"):
                app["customer_seen"] = True
        _save_loan_apps(all_apps)

    # Stats strip
    st.markdown(f"""
<div class="stat-strip">
  <div class="stat-cell"><div class="stat-lbl">Active Loans</div><div class="stat-val">{n_loans}</div></div>
  <div class="stat-cell"><div class="stat-lbl">Total Outstanding</div><div class="stat-val">{_fmt_rs(total_loan)}</div></div>
  <div class="stat-cell">
    <div class="stat-lbl">Loan Eligibility</div>
    <div class="stat-val" style="color:{'var(--success)' if credit>=650 else 'var(--danger)'};">
      {'Eligible' if credit>=650 else 'Under Review'}
    </div>
  </div>
</div>""", unsafe_allow_html=True)

    # Existing loans
    if not my_loans.empty:
        st.markdown('<div style="font-size:.78rem;font-weight:800;color:var(--text);margin-bottom:.4rem;">Active Loans</div>', unsafe_allow_html=True)
        for _, lr in my_loans.iterrows():
            l_st  = str(lr.get("status", "active")).lower()
            bc    = ("var(--success-bg)","var(--success)") if l_st=="active" else ("var(--surface2)","var(--muted)")
            md    = max(0, lr.get("tenure_months", 12) - 6)
            pcd   = min(100, int(md / max(1, lr.get("tenure_months", 12)) * 100))
            st.markdown(f"""
<div class="loan-card">
  <div class="loan-top">
    <div class="loan-id">{lr.get('loan_id','—')}</div>
    <div class="loan-badge" style="background:{bc[0]};color:{bc[1]};">{l_st.title()}</div>
  </div>
  <div class="loan-amount">₹{float(lr.get('amount',0)):,.0f}</div>
  <div class="loan-meta">
    Interest: {lr.get('interest_rate','—')}% p.a. &nbsp;&middot;&nbsp;
    Tenure: {lr.get('tenure_months','—')} months &nbsp;&middot;&nbsp;
    EMI: ₹{int(float(lr.get('amount',0)) * float(lr.get('interest_rate',10)) / 12 / 100 + float(lr.get('amount',0)) / max(1,int(lr.get('tenure_months',12)))):,}/mo
  </div>
  <div class="loan-bar-wrap"><div class="loan-bar-fill" style="width:{pcd}%;"></div></div>
  <div style="font-size:.69rem;color:var(--muted2);margin-top:.22rem;">{pcd}% repaid</div>
</div>""", unsafe_allow_html=True)

    # Application history
    if my_apps:
        st.divider()
        st.markdown('<div style="font-size:.78rem;font-weight:800;color:var(--text);margin-bottom:.4rem;">Loan Applications</div>', unsafe_allow_html=True)
        for app in sorted(my_apps, key=lambda x: x.get("applied_at",""), reverse=True):
            status  = app.get("status", "pending")
            badge_cls = {"pending": "lapp-pending", "approved": "lapp-approved", "rejected": "lapp-rejected"}.get(status, "lapp-pending")
            badge_lbl = {"pending": "⏳ Pending Review", "approved": "✅ Approved", "rejected": "❌ Rejected"}.get(status, status.title())
            remark_html = f'<div class="lapp-remark">{ico("chat",13)} Manager: {app["remarks"]}</div>' if app.get("remarks") else ""
            st.markdown(f"""
<div class="lapp-card">
  <div class="lapp-header">
    <div class="lapp-id">{app['id']} &nbsp;·&nbsp; {app.get('purpose','—')}</div>
    <span class="lapp-badge {badge_cls}">{badge_lbl}</span>
  </div>
  <div class="lapp-amount">₹{app.get('amount',0):,}</div>
  <div class="lapp-meta">Tenure: {app.get('tenure_months','—')} months &nbsp;·&nbsp; Applied: {str(app.get('applied_at',''))[:10]}</div>
  {remark_html}
</div>""", unsafe_allow_html=True)

    # Apply for a new loan
    st.divider()
    st.markdown('<div style="font-size:.78rem;font-weight:800;color:var(--text);margin-bottom:.6rem;">Apply for a New Loan</div>', unsafe_allow_html=True)

    if credit < 600:
        st.warning("Your current credit score is below the minimum threshold (600) for new loan applications. Please improve your credit score and try again.")
    elif any(a.get("status") == "pending" for a in my_apps):
        st.info("You already have a pending loan application under review. Please wait for the manager's decision before applying again.")
    else:
        _panel_loan_apply(cid, username, name, income, credit, n_loans, balance, crow)


def _panel_loan_apply(cid, username, name, income, credit, n_loans, balance, crow):
    with st.form("loan_apply_form"):
        st.markdown(f'<div class="action-panel-title">{ico("apply",15)} New Loan Application</div>', unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            purpose  = st.selectbox("Loan Purpose", LOAN_PURPOSES, key="la_purpose")
            amount   = st.number_input("Loan Amount (₹)", min_value=10000, max_value=5000000,
                                       value=100000, step=10000, key="la_amount")
        with c2:
            tenure   = st.selectbox("Tenure (months)", LOAN_TENURES,
                                    index=LOAN_TENURES.index(36), key="la_tenure")
            emp_type = st.selectbox("Employment Type",
                                    ["Salaried", "Self-Employed", "Business Owner",
                                     "Government Employee", "Retired", "Other"], key="la_emp")

        col_a, col_b = st.columns(2)
        with col_a:
            employer = st.text_input("Employer / Company Name", placeholder="e.g. Infosys Ltd.", key="la_emp_name")
        with col_b:
            yrs_emp  = st.number_input("Years at Current Job", min_value=0, max_value=40, value=2, step=1, key="la_yrs")

        extra_note = st.text_area("Additional Notes (optional)", placeholder="Any additional information for the manager…", key="la_note", height=80)

        # Auto-calculate EMI
        rate_annual = 10.5 if credit >= 750 else (11.5 if credit >= 700 else (12.5 if credit >= 650 else 14.0))
        rate_monthly = rate_annual / 12 / 100
        emi = amount * rate_monthly * (1 + rate_monthly)**tenure / ((1 + rate_monthly)**tenure - 1)
        emi_to_income = (emi / income) * 100

        st.markdown(f"""
<div style="background:var(--surface2);border:1px solid var(--border);border-radius:11px;padding:.7rem 1rem;margin:.5rem 0;">
  <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;">
    <div><div class="stat-lbl">Indicative EMI</div><div style="font-size:1.1rem;font-weight:900;color:var(--primary);">₹{emi:,.0f}/mo</div></div>
    <div><div class="stat-lbl">Interest Rate</div><div style="font-size:1.1rem;font-weight:900;color:var(--text);">{rate_annual}% p.a.</div></div>
    <div><div class="stat-lbl">EMI / Income</div><div style="font-size:1.1rem;font-weight:900;color:{'var(--danger)' if emi_to_income>50 else 'var(--success)'};">{emi_to_income:.1f}%</div></div>
  </div>
  {'<div style="font-size:.75rem;color:var(--warn);margin-top:.35rem;">⚠ EMI exceeds 50% of monthly income — approval may be difficult.</div>' if emi_to_income > 50 else ''}
</div>""", unsafe_allow_html=True)

        submitted = st.form_submit_button("Submit Loan Application", type="primary", use_container_width=True)
        if submitted:
            if not employer.strip():
                st.error("Please enter your employer / company name.")
            else:
                new_app = {
                    "id":            _next_loan_app_id(),
                    "customer_id":   int(cid),
                    "username":      username,
                    "name":          name,
                    "amount":        int(amount),
                    "purpose":       purpose,
                    "tenure_months": int(tenure),
                    "employment":    emp_type,
                    "employer":      employer.strip(),
                    "years_employed":int(yrs_emp),
                    "extra_note":    extra_note.strip(),
                    "income":        int(income),
                    "credit_score":  int(credit),
                    "existing_loans":int(n_loans),
                    "indicative_emi":round(emi, 2),
                    "rate_used":     rate_annual,
                    "emi_to_income": round(emi_to_income, 2),
                    "status":        "pending",
                    "applied_at":    datetime.now().isoformat(),
                    "reviewed_at":   None,
                    "reviewed_by":   None,
                    "remarks":       None,
                    "customer_seen": False,
                }
                apps = _load_loan_apps()
                apps.append(new_app)
                _save_loan_apps(apps)
                st.success(f"✅ Loan application **{new_app['id']}** submitted successfully! "
                           f"The bank manager will review your application within 2–3 business days.")
                st.rerun()


def _tab_transactions_customer(my_txns, username):
    if not my_txns.empty:
        col_c, col_s = st.columns([1.5, 1])
        with col_c:
            st.markdown("**Spending by Category**")
            tg = my_txns.groupby("type")["amount"].sum().reset_index()
            tg.columns = ["Category", "Amount (₹)"]
            st.bar_chart(tg.set_index("Category"), use_container_width=True, height=200)
        with col_s:
            st.markdown("**Status Breakdown**")
            sg = my_txns["status"].value_counts().reset_index()
            sg.columns = ["Status", "Count"]
            st.bar_chart(sg.set_index("Status"), use_container_width=True, height=200)
        st.divider()
        st.markdown("**All Transactions**")
        df2 = my_txns.copy()
        df2["amount"] = df2["amount"].apply(lambda x: f"₹{x:,.0f}")
        df2["reason"]  = df2["reason"].fillna("—")
        st.dataframe(df2, use_container_width=True, hide_index=True)
        csv = my_txns.to_csv(index=False).encode()
        st.download_button("Download CSV", csv, f"vaultiq_txns_{username}.csv", "text/csv", use_container_width=True)
    else:
        st.info("No transaction history found.")


def _tab_messages_customer(username, name):
    messages = _load_messages()
    # My thread: messages from me to staff and from staff to me
    my_msgs  = [m for m in messages
                if m.get("from") == username or m.get("to") == username]
    my_msgs.sort(key=lambda x: x.get("sent_at",""))

    # Mark staff replies as read
    updated = False
    for m in messages:
        if m.get("to") == username and not m.get("read_customer", False):
            m["read_customer"] = True; updated = True
    if updated: _save_messages(messages)

    st.markdown('<div style="font-size:.78rem;font-weight:800;color:var(--text);margin-bottom:.5rem;">Messages with Bank</div>', unsafe_allow_html=True)

    if my_msgs:
        st.markdown('<div style="background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:.8rem 1rem;max-height:380px;overflow-y:auto;margin-bottom:.6rem;">', unsafe_allow_html=True)
        for m in my_msgs:
            is_mine = m.get("from") == username
            side    = "mine" if is_mine else "other"
            sender  = "You" if is_mine else ("🏦 VaultIQ Manager" if m.get("from_role") == "staff" else m.get("from","Bank"))
            ts      = str(m.get("sent_at",""))[:16].replace("T"," ")
            st.markdown(f"""
<div class="msg-bubble-wrap">
  <div class="msg-bubble {side}">{m.get('body','')}</div>
  <div class="msg-bubble-meta {side}">{sender} · {ts}</div>
</div>""", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.markdown('<div style="text-align:center;padding:1.5rem;color:var(--muted2);font-size:.88rem;">No messages yet. Start a conversation with your bank manager below.</div>', unsafe_allow_html=True)

    # Compose
    st.markdown('<div class="compose-box">', unsafe_allow_html=True)
    st.markdown('<div style="font-size:.76rem;font-weight:700;color:var(--primary);margin-bottom:.4rem;text-transform:uppercase;letter-spacing:.06em;">Send a Message to Bank</div>', unsafe_allow_html=True)
    with st.form("compose_cust", clear_on_submit=True):
        body = st.text_area("Your message", placeholder="Type your message here — ask about your account, loan status, or any bank-related query…", height=100, key="cust_msg_body")
        if st.form_submit_button("Send Message", type="primary", use_container_width=True):
            if body.strip():
                new_msg = {
                    "id":            _next_msg_id(),
                    "from":          username,
                    "from_role":     "customer",
                    "from_name":     name,
                    "to":            "staff",
                    "to_role":       "staff",
                    "body":          body.strip(),
                    "sent_at":       datetime.now().isoformat(),
                    "read_staff":    False,
                    "read_customer": True,
                }
                msgs = _load_messages()
                msgs.append(new_msg)
                _save_messages(msgs)
                st.rerun()
            else:
                st.warning("Please type a message before sending.")
    st.markdown("</div>", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════
#  QUICK ACTION PANELS
# ════════════════════════════════════════════════════════════════
def _panel_transfer(cid, username, balance):
    done_key = f"transfer_done_{cid}"
    st.markdown(f'<div class="action-panel"><div class="action-panel-title">{ico("send",15)} Fund Transfer</div>', unsafe_allow_html=True)

    if st.session_state.action_done.get(done_key):
        dd = st.session_state.action_done[done_key]
        st.markdown(f'<div class="ap-success">{ico("check",15)} Transfer of ₹{dd["amount"]:,} to {dd["to"]} ({dd["acct"]}) submitted. Reference: <strong>{dd["ref"]}</strong></div>', unsafe_allow_html=True)
        if st.button("Make another transfer", key="tr_again"):
            del st.session_state.action_done[done_key]; st.rerun()
    else:
        c1, c2 = st.columns(2)
        with c1:
            beneficiary = st.text_input("Beneficiary Name", placeholder="Full name", key="tr_name")
            acct_num    = st.text_input("Account Number", placeholder="12-digit number", key="tr_acct")
        with c2:
            bank   = st.selectbox("Bank", ["VaultIQ Bank","State Bank of India","HDFC Bank","ICICI Bank",
                                           "Axis Bank","Kotak Mahindra","Punjab National Bank","Canara Bank"], key="tr_bank")
            purpose = st.selectbox("Purpose", ["Family Transfer","Business Payment","Rent",
                                               "Education","Medical","Other"], key="tr_purpose")
        amt = st.number_input("Amount (₹)", min_value=1, max_value=int(balance), value=1000, step=100, key="tr_amt")
        st.caption(f"Available balance: ₹{balance:,.0f}")
        c_btn, _ = st.columns([1, 2])
        with c_btn:
            if st.button("Transfer Now", type="primary", key="tr_submit", use_container_width=True):
                if not beneficiary.strip():
                    st.error("Enter beneficiary name.")
                elif len(str(acct_num).strip()) < 8:
                    st.error("Enter a valid account number.")
                elif amt > balance:
                    st.error(f"Insufficient balance. Available: ₹{balance:,.0f}")
                else:
                    ref = "VIQ" + "".join(random.choices(string.digits, k=9))
                    st.session_state.action_done[done_key] = {
                        "amount": amt, "to": beneficiary.strip(),
                        "acct": "•••• " + str(acct_num).strip()[-4:], "ref": ref
                    }; st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def _panel_pay(cid, username, balance):
    done_key = f"pay_done_{cid}"
    st.markdown(f'<div class="action-panel"><div class="action-panel-title">{ico("pay",15)} Bill Payment</div>', unsafe_allow_html=True)

    if st.session_state.action_done.get(done_key):
        dd = st.session_state.action_done[done_key]
        st.markdown(f'<div class="ap-success">{ico("check",15)} ₹{dd["amount"]:,} paid for <strong>{dd["biller"]}</strong> (Consumer: {dd["consumer"]}). Reference: <strong>{dd["ref"]}</strong></div>', unsafe_allow_html=True)
        if st.button("Pay another bill", key="pay_again"):
            del st.session_state.action_done[done_key]; st.rerun()
    else:
        c1, c2 = st.columns(2)
        with c1:
            biller   = st.selectbox("Biller Category", BILLERS, key="pay_biller")
            consumer = st.text_input("Consumer / Account ID", placeholder="Enter ID", key="pay_cons")
        with c2:
            amt     = st.number_input("Amount (₹)", min_value=1, max_value=int(balance), value=500, step=50, key="pay_amt")
            remarks = st.text_input("Remarks (optional)", placeholder="e.g. March bill", key="pay_rmk")
        c_btn, _ = st.columns([1, 2])
        with c_btn:
            if st.button("Pay Now", type="primary", key="pay_submit", use_container_width=True):
                if not consumer.strip():
                    st.error("Enter consumer / account ID.")
                else:
                    ref = "BILL" + "".join(random.choices(string.digits, k=8))
                    st.session_state.action_done[done_key] = {
                        "amount": amt, "biller": biller, "consumer": consumer.strip(), "ref": ref
                    }; st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def _panel_invest(credit):
    st.markdown(f'<div class="action-panel"><div class="action-panel-title">{ico("invest",15)} Investment Options</div>', unsafe_allow_html=True)
    t1, t2 = st.tabs(["Fixed Deposits", "SIP / Mutual Funds"])
    with t1:
        st.markdown("**VaultIQ FD Interest Rates** (p.a.)")
        for tenure, rate in FD_RATES:
            st.markdown(f'<div class="rate-row"><span class="rate-lbl">{tenure}</span><span class="rate-val">{rate}</span></div>', unsafe_allow_html=True)
        st.caption("Senior citizens get an additional 0.50% p.a. | TDS as per IT Act.")
    with t2:
        st.markdown("**Popular SIP Plans**")
        plans = [
            ("VaultIQ Equity Fund",   "18.4%","High",  "₹500/mo"),
            ("VaultIQ Balanced Fund", "12.1%","Medium","₹500/mo"),
            ("VaultIQ Debt Fund",      "7.8%","Low",   "₹500/mo"),
            ("VaultIQ ELSS Fund",     "16.2%","High",  "₹500/mo"),
        ]
        for p_name, p_ret, p_risk, p_min in plans:
            rc = ("var(--danger)","var(--warn)","var(--success)")[["High","Medium","Low"].index(p_risk)]
            st.markdown(f"""
<div class="rate-row">
  <div>
    <div style="font-size:.84rem;font-weight:700;color:var(--text)">{p_name}</div>
    <div style="font-size:.7rem;color:var(--muted2)">Min {p_min} · <span style="color:{rc};font-weight:700">{p_risk} Risk</span></div>
  </div>
  <span style="font-size:.9rem;font-weight:800;color:var(--success)">{p_ret}</span>
</div>""", unsafe_allow_html=True)
        if credit >= 700:
            st.success("Your credit score qualifies you for premium investment plans.")
    st.markdown("</div>", unsafe_allow_html=True)


def _panel_statement(my_txns):
    st.markdown(f'<div class="action-panel"><div class="action-panel-title">{ico("stmt",15)} Account Statement</div>', unsafe_allow_html=True)
    if not my_txns.empty:
        total_dr = my_txns[my_txns["status"] == "completed"]["amount"].sum()
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Transactions", len(my_txns))
        c2.metric("Total Debited",      f"₹{total_dr:,.0f}")
        c3.metric("Blocked / Flagged",  len(my_txns[my_txns["status"].isin(["blocked","flagged"])]))
        df2 = my_txns.copy()
        df2["amount"] = df2["amount"].apply(lambda x: f"₹{x:,.0f}")
        df2["reason"]  = df2["reason"].fillna("—")
        st.dataframe(df2, use_container_width=True, hide_index=True, height=200)
        csv = my_txns.to_csv(index=False).encode()
        st.download_button("Download Statement (CSV)", csv, "vaultiq_statement.csv",
                           "text/csv", type="primary", use_container_width=True, key="dl_stmt")
    else:
        st.info("No transactions found.")
    st.markdown("</div>", unsafe_allow_html=True)


def _render_txn_list(my_txns):
    st.markdown('<div class="txn-section"><div class="txn-header"><div class="txn-title">Recent Transactions</div></div>', unsafe_allow_html=True)
    for _, row in my_txns.tail(6).iloc[::-1].iterrows():
        txn_type = str(row.get("type", "other")).lower()
        status   = str(row.get("status", "")).lower()
        amount   = float(row.get("amount", 0))
        d_str    = str(row.get("date", ""))
        reason   = str(row.get("reason", "")) if pd.notna(row.get("reason")) else ""
        icon_key = "purchase" if txn_type=="purchase" else ("transfer" if txn_type=="transfer" else "txn")
        icon_bg  = "var(--primary-dim)" if txn_type=="purchase" else ("var(--success-bg)" if txn_type=="transfer" else "var(--surface2)")
        icon_fill= "var(--primary)" if txn_type=="purchase" else ("var(--success)" if txn_type=="transfer" else "var(--muted)")
        if status == "completed":
            amt_col = "var(--danger)"; amt_sign = "-"
            badge_html = '<span class="txn-badge" style="background:var(--success-bg);color:var(--success);">Completed</span>'
        elif status == "blocked":
            amt_col = "var(--muted2)"; amt_sign = ""
            badge_html = '<span class="txn-badge" style="background:var(--danger-bg);color:var(--danger);">Blocked</span>'
        elif status == "flagged":
            amt_col = "var(--warn)"; amt_sign = ""
            badge_html = '<span class="txn-badge" style="background:var(--warn-bg);color:var(--warn);">Flagged</span>'
        else:
            amt_col = "var(--text)"; amt_sign = ""; badge_html = ""
        st.markdown(f"""
<div class="txn-row">
  <div class="txn-icon" style="background:{icon_bg};">{ico(icon_key,17,icon_fill)}</div>
  <div>
    <div class="txn-name">{txn_type.title()} {badge_html}</div>
    <div class="txn-date">{d_str}{(" · "+reason.replace("_"," ")) if reason else ""}</div>
  </div>
  <div class="txn-amount" style="color:{amt_col};">{amt_sign}₹{amount:,.0f}</div>
</div>""", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════
#  ADMIN / STAFF PORTAL  — role-based
# ════════════════════════════════════════════════════════════════
ROLE_HEADER = {
    "admin":     ("Admin Monitoring Dashboard",      "Full system access · Users · Processes · MCP · Logs"),
    "manager":   ("Business Intelligence Dashboard", "Customers · Loan Requests · Messages · Reports"),
    "developer": ("Platform Engineering Dashboard",  "System processes · MCP registry · Live logs · Cache"),
}
ROLE_BADGE = {
    "admin":     ("rb-admin",     "Administrator"),
    "manager":   ("rb-manager",   "Manager"),
    "developer": ("rb-developer", "Developer"),
}

def show_admin():
    user  = st.session_state.logged_in_user
    aname = user["username"]
    role  = user.get("role", "admin")
    dept  = user.get("dept", "Operations")
    badge_cls, badge_lbl = ROLE_BADGE.get(role, ("rb-admin","Admin"))
    header_title, header_sub = ROLE_HEADER.get(role, ROLE_HEADER["admin"])

    pending_loans = _pending_loan_count()
    unread_msgs   = _unread_for(aname, role)

    # ── Sidebar ──────────────────────────────────────────────
    with st.sidebar:
        st.markdown(f"""
<div class="sb-brand">
  <div class="sb-brand-icon">{ico("vault",18)}</div>
  <div class="sb-brand-name">Vault<span>IQ</span></div>
</div>""", unsafe_allow_html=True)

        init = user["name"].split()[0][0] + (user["name"].split()[-1][0] if len(user["name"].split()) > 1 else "")
        st.markdown(f"""
<div class="sb-card">
  <div class="sb-avatar">{init.upper()}</div>
  <div class="sb-name">{user['name']}</div>
  <div class="sb-row"><span class="sb-lbl">Username</span><span class="sb-val">{aname}</span></div>
  <div class="sb-row"><span class="sb-lbl">Department</span><span class="sb-val">{dept}</span></div>
  <div><span class="sb-role-badge {badge_cls}">{badge_lbl}</span></div>
</div>""", unsafe_allow_html=True)

        if pending_loans > 0:
            st.markdown(f'<div class="lapp-notif">{ico("bell",14)} {pending_loans} loan application{"s" if pending_loans>1 else ""} awaiting review</div>', unsafe_allow_html=True)

        if unread_msgs > 0:
            st.markdown(f'<div class="lapp-notif" style="background:linear-gradient(135deg,#0047CC,#0033A0);">{ico("chat",14)} {unread_msgs} unread message{"s" if unread_msgs>1 else ""} from customers</div>', unsafe_allow_html=True)

        st.divider()
        _theme_toggle("admin")
        st.divider()

        if role in ("admin", "developer"):
            if st.button("Clear Cache", use_container_width=True, key="sb_cc"):
                clear_cache(); log_admin_action(aname, "clear_cache"); st.success("Cache cleared.")

        if role == "admin":
            if st.button("Reset All Limits", use_container_width=True, key="sb_rl"):
                _reset_all(); log_admin_action(aname, "reset_limits"); st.success("Limits reset."); st.rerun()

        if role == "manager":
            if st.button("Export Report (CSV)", use_container_width=True, key="sb_exp"):
                st.session_state["mgr_export"] = True

        st.divider()
        if st.button("Sign Out", use_container_width=True, key="admin_signout"):
            log_logout(aname); st.session_state.logged_in_user = None; st.rerun()

    # ── Page header ──────────────────────────────────────────
    st.markdown(f"""
<div class="page-header">
  <h2>{header_title}</h2>
  <p>VaultIQ &nbsp;·&nbsp; {header_sub} &nbsp;·&nbsp; {date.today().strftime("%B %d, %Y")}</p>
</div>""", unsafe_allow_html=True)

    all_stats = get_all_user_stats()

    # ── ADMIN: full tabs ──────────────────────────────────────
    if role == "admin":
        loan_lbl = f"Loan Requests {'🔴' if pending_loans else ''}"
        msg_lbl  = f"Messages {'🔴' if unread_msgs else ''}"
        tab_ov, tab_u, tab_s, tab_p, tab_mcp, tab_log, tab_lr, tab_msg = st.tabs([
            "Overview", "Users", "Search", "Processes", "MCP Registry", "Live Log", loan_lbl, msg_lbl
        ])
        with tab_ov:  _tab_overview(all_stats)
        with tab_u:   _tab_users(all_stats, aname)
        with tab_s:   _tab_search(all_stats, aname)
        with tab_p:   _tab_processes()
        with tab_mcp: _tab_mcp()
        with tab_log: _tab_log()
        with tab_lr:  _tab_loan_requests(aname)
        with tab_msg: _tab_messages_staff(aname, role)

    # ── MANAGER ───────────────────────────────────────────────
    elif role == "manager":
        loan_lbl = f"Loan Requests {'🔴 ('+str(pending_loans)+')' if pending_loans else ''}"
        msg_lbl  = f"Messages {'🔴 ('+str(unread_msgs)+')' if unread_msgs else ''}"
        tab_ov, tab_u, tab_s, tab_r, tab_lr, tab_msg = st.tabs([
            "Overview", "Customers", "Search", "Reports", loan_lbl, msg_lbl
        ])
        with tab_ov: _tab_overview(all_stats)
        with tab_u:
            st.markdown("**Customer Activity Summary**")
            if all_stats:
                rows = [{"User": u, "Queries": s["total_queries"], "Cache hits": s["cache_hits"],
                         "Cost $": round(s["est_cost_usd"], 6), "Today": f"{_today(u)}/{DAILY_LIMIT}"}
                        for u, s in sorted(all_stats.items(), key=lambda x: -x[1]["total_queries"])]
                st.dataframe(rows, use_container_width=True)
            else:
                st.info("No activity recorded yet.")
        with tab_s:  _tab_search(all_stats, aname, can_reset=False)
        with tab_r:  _tab_reports(all_stats)
        with tab_lr: _tab_loan_requests(aname)
        with tab_msg: _tab_messages_staff(aname, role)

    # ── DEVELOPER ─────────────────────────────────────────────
    elif role == "developer":
        tab_p, tab_mcp, tab_log, tab_cache = st.tabs([
            "System Processes", "MCP Registry", "Live Log", "Cache Inspector"
        ])
        with tab_p:   _tab_processes()
        with tab_mcp: _tab_mcp()
        with tab_log: _tab_log()
        with tab_cache:
            st.markdown("**Redis / Cache Status**")
            ci = get_cache_info()
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Backend", ci.get("backend","—"))
            c2.metric("Keys",    ci.get("keys",0))
            c3.metric("Entries", ci.get("cache_entries",0))
            c4.metric("Memory",  ci.get("used_memory","N/A"))
            st.divider(); st.json(ci); st.divider()
            if st.button("Clear Cache", type="primary", key="dev_cc2"):
                clear_cache(); log_admin_action(aname, "clear_cache"); st.success("Cache cleared.")


# ════════════════════════════════════════════════════════════════
#  LOAN REQUESTS TAB (manager / admin)
# ════════════════════════════════════════════════════════════════
def _tab_loan_requests(reviewer_name):
    apps     = _load_loan_apps()
    pending  = [a for a in apps if a.get("status") == "pending"]
    resolved = [a for a in apps if a.get("status") in ("approved","rejected")]

    c1, c2, c3 = st.columns(3)
    c1.metric("Pending Review",  len(pending))
    c2.metric("Approved",        sum(1 for a in apps if a.get("status")=="approved"))
    c3.metric("Rejected",        sum(1 for a in apps if a.get("status")=="rejected"))
    st.divider()

    if pending:
        st.markdown(f'<div style="font-size:.82rem;font-weight:800;color:var(--warn);margin-bottom:.5rem;">⏳ {len(pending)} Application{"s" if len(pending)>1 else ""} Awaiting Decision</div>', unsafe_allow_html=True)
        for app in pending:
            cid_row = _customer_row(app.get("customer_id"))
            with st.expander(f"📋 {app['id']} — {app['name']} — ₹{app['amount']:,} — {app['purpose']}", expanded=True):
                # Customer profile summary
                col_a, col_b = st.columns([1.2, 1])
                with col_a:
                    st.markdown(f"""
<div class="admin-card">
  <h4>Customer Profile</h4>
  <table class="sn-table">
    <tr><th>Field</th><th>Value</th></tr>
    <tr><td>Customer ID</td><td>{app.get('customer_id','—')}</td></tr>
    <tr><td>Name</td><td>{app.get('name','—')}</td></tr>
    <tr><td>Monthly Income</td><td>₹{app.get('income',0):,}</td></tr>
    <tr><td>Credit Score</td><td>{app.get('credit_score','—')} {'✅' if app.get('credit_score',0)>=700 else '⚠'}</td></tr>
    <tr><td>Existing Loans</td><td>{app.get('existing_loans','—')}</td></tr>
    <tr><td>Employment</td><td>{app.get('employment','—')} at {app.get('employer','—')} ({app.get('years_employed','—')} yrs)</td></tr>
  </table>
</div>""", unsafe_allow_html=True)
                with col_b:
                    emi_ratio = app.get("emi_to_income", 0)
                    risk = "🟢 Low Risk" if emi_ratio < 30 else ("🟡 Moderate Risk" if emi_ratio < 50 else "🔴 High Risk")
                    st.markdown(f"""
<div class="admin-card">
  <h4>Loan Details</h4>
  <table class="sn-table">
    <tr><th>Field</th><th>Value</th></tr>
    <tr><td>Amount</td><td>₹{app.get('amount',0):,}</td></tr>
    <tr><td>Purpose</td><td>{app.get('purpose','—')}</td></tr>
    <tr><td>Tenure</td><td>{app.get('tenure_months','—')} months</td></tr>
    <tr><td>Interest Rate</td><td>{app.get('rate_used','—')}% p.a.</td></tr>
    <tr><td>Indicative EMI</td><td>₹{app.get('indicative_emi',0):,.0f}/mo</td></tr>
    <tr><td>EMI / Income</td><td>{emi_ratio:.1f}% — {risk}</td></tr>
  </table>
</div>""", unsafe_allow_html=True)

                if app.get("extra_note"):
                    st.markdown(f'<div class="lapp-remark" style="margin-bottom:.5rem;">📝 Customer Note: {app["extra_note"]}</div>', unsafe_allow_html=True)

                st.markdown(f'<div style="font-size:.71rem;color:var(--muted2);">Applied on {str(app.get("applied_at",""))[:16].replace("T"," ")}</div>', unsafe_allow_html=True)

                # Decision controls
                st.markdown("<div style='height:.3rem'></div>", unsafe_allow_html=True)
                rm_col, btn_a, btn_r = st.columns([2, 1, 1])
                with rm_col:
                    remarks = st.text_input(f"Remarks for {app['name']}", placeholder="Optional comments to the customer…", key=f"rmk_{app['id']}")
                with btn_a:
                    st.markdown("<div style='padding-top:1.5rem'>", unsafe_allow_html=True)
                    if st.button(f"✅ Approve", key=f"approve_{app['id']}", use_container_width=True, type="primary"):
                        _update_loan_decision(app["id"], "approved", reviewer_name, remarks)
                        log_admin_action(reviewer_name, f"loan_approved:{app['id']}")
                        st.success(f"Loan {app['id']} approved!"); st.rerun()
                    st.markdown("</div>", unsafe_allow_html=True)
                with btn_r:
                    st.markdown("<div style='padding-top:1.5rem'>", unsafe_allow_html=True)
                    if st.button(f"❌ Reject", key=f"reject_{app['id']}", use_container_width=True):
                        _update_loan_decision(app["id"], "rejected", reviewer_name, remarks)
                        log_admin_action(reviewer_name, f"loan_rejected:{app['id']}")
                        st.warning(f"Loan {app['id']} rejected."); st.rerun()
                    st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.success("No pending loan applications. All caught up!")

    if resolved:
        st.divider()
        with st.expander(f"Past Decisions ({len(resolved)})"):
            for app in sorted(resolved, key=lambda x: x.get("reviewed_at",""), reverse=True):
                badge = "✅ Approved" if app["status"]=="approved" else "❌ Rejected"
                col_cls = "lapp-approved" if app["status"]=="approved" else "lapp-rejected"
                st.markdown(f"""
<div class="lapp-card" style="margin-bottom:.4rem;">
  <div class="lapp-header">
    <div class="lapp-id">{app['id']} — {app['name']}</div>
    <span class="lapp-badge {col_cls}">{badge}</span>
  </div>
  <div class="lapp-meta">₹{app.get('amount',0):,} · {app.get('purpose','—')} · Reviewed by {app.get('reviewed_by','—')} on {str(app.get('reviewed_at',''))[:10]}</div>
  {'<div class="lapp-remark">'+app["remarks"]+'</div>' if app.get("remarks") else ""}
</div>""", unsafe_allow_html=True)


def _update_loan_decision(app_id, status, reviewer, remarks):
    apps = _load_loan_apps()
    for app in apps:
        if app["id"] == app_id:
            app["status"]       = status
            app["reviewed_by"]  = reviewer
            app["reviewed_at"]  = datetime.now().isoformat()
            app["remarks"]      = remarks.strip() if remarks else None
            app["customer_seen"]= False
            break
    _save_loan_apps(apps)


# ════════════════════════════════════════════════════════════════
#  MESSAGES TAB (staff side)
# ════════════════════════════════════════════════════════════════
def _tab_messages_staff(staff_username, role):
    messages = _load_messages()

    # Customer messages (from customers to staff)
    from_customers = [m for m in messages if m.get("from_role") == "customer"]
    from_customers.sort(key=lambda x: x.get("sent_at",""), reverse=True)

    # Group by customer
    customers_seen = {}
    for m in from_customers:
        cu = m.get("from", "unknown")
        if cu not in customers_seen:
            customers_seen[cu] = {"name": m.get("from_name", cu), "msgs": [], "unread": 0}
        customers_seen[cu]["msgs"].append(m)
        if not m.get("read_staff", False):
            customers_seen[cu]["unread"] += 1

    col_list, col_thread = st.columns([1, 2])

    with col_list:
        st.markdown('<div style="font-size:.76rem;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:.4rem;">Customer Inbox</div>', unsafe_allow_html=True)
        if not customers_seen:
            st.info("No customer messages yet.")
        else:
            for cu, info in customers_seen.items():
                unread_dot = f'<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#E53E3E;margin-left:4px;"></span>' if info["unread"] > 0 else ""
                last_msg = info["msgs"][0] if info["msgs"] else {}
                preview  = str(last_msg.get("body",""))[:55] + ("…" if len(str(last_msg.get("body",""))) > 55 else "")
                ts       = str(last_msg.get("sent_at",""))[:10]
                sel_key  = f"sel_cust_{cu}"
                if sel_key not in st.session_state:
                    st.session_state[sel_key] = False

                if st.button(f"👤 {info['name']} {'🔴' if info['unread'] else ''}\n{preview}", key=f"mb_{cu}", use_container_width=True):
                    st.session_state["staff_chat_with"] = cu
                    # Mark as read
                    updated_msgs = _load_messages()
                    for m in updated_msgs:
                        if m.get("from") == cu:
                            m["read_staff"] = True
                    _save_messages(updated_msgs)
                    st.rerun()

    with col_thread:
        chat_with = st.session_state.get("staff_chat_with")
        if not chat_with:
            st.markdown('<div style="text-align:center;padding:3rem 1rem;color:var(--muted2);">Select a customer from the list to view and reply to their messages.</div>', unsafe_allow_html=True)
        else:
            # Find customer info
            df = _load_customers()
            crow = df[df["username"] == chat_with]
            cust_name = crow.iloc[0]["name"] if not crow.empty else chat_with
            cust_income = int(crow.iloc[0]["income"]) if not crow.empty else 0
            cust_credit = int(crow.iloc[0]["credit_score"]) if not crow.empty else 0

            st.markdown(f"""
<div style="background:var(--surface2);border:1px solid var(--border);border-radius:11px;padding:.55rem .85rem;margin-bottom:.5rem;display:flex;justify-content:space-between;align-items:center;">
  <div>
    <div style="font-size:.84rem;font-weight:700;color:var(--text);">{cust_name} (@{chat_with})</div>
    <div style="font-size:.72rem;color:var(--muted2);">Income: ₹{cust_income:,}/mo &nbsp;·&nbsp; Credit Score: {cust_credit}</div>
  </div>
  <a href="#" style="font-size:.72rem;color:var(--primary);">View Profile ↗</a>
</div>""", unsafe_allow_html=True)

            # Thread display
            thread = [m for m in _load_messages()
                      if m.get("from") == chat_with or (m.get("to") == chat_with and m.get("from_role") == "staff")]
            thread.sort(key=lambda x: x.get("sent_at",""))

            st.markdown('<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:.75rem;max-height:320px;overflow-y:auto;margin-bottom:.5rem;">', unsafe_allow_html=True)
            for m in thread:
                is_staff = m.get("from_role") == "staff"
                side     = "mine" if is_staff else "other"
                sender   = f"🏦 {m.get('from_name', staff_username)}" if is_staff else f"👤 {m.get('from_name', chat_with)}"
                ts       = str(m.get("sent_at",""))[:16].replace("T"," ")
                st.markdown(f"""
<div class="msg-bubble-wrap">
  <div class="msg-bubble {side}">{m.get('body','')}</div>
  <div class="msg-bubble-meta {side}">{sender} · {ts}</div>
</div>""", unsafe_allow_html=True)
            if not thread:
                st.markdown('<div style="color:var(--muted2);text-align:center;padding:1rem;">No messages yet.</div>', unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

            # Reply form
            with st.form(f"staff_reply_{chat_with}", clear_on_submit=True):
                reply = st.text_area("Reply", placeholder=f"Write your reply to {cust_name}…", height=80, key="staff_reply_body")
                if st.form_submit_button("Send Reply", type="primary", use_container_width=True):
                    if reply.strip():
                        new_msg = {
                            "id":           _next_msg_id(),
                            "from":         staff_username,
                            "from_role":    "staff",
                            "from_name":    f"VaultIQ Manager",
                            "to":           chat_with,
                            "to_role":      "customer",
                            "body":         reply.strip(),
                            "sent_at":      datetime.now().isoformat(),
                            "read_staff":   True,
                            "read_customer":False,
                        }
                        msgs = _load_messages()
                        msgs.append(new_msg)
                        _save_messages(msgs)
                        st.rerun()


# ── Shared admin tab components ──────────────────────────────────
def _tab_overview(all_stats):
    ci = get_cache_info()
    ok_cls = "rb-g" if ci.get("connected") else "rb-r"
    ok_lbl = "Connected" if ci.get("connected") else "Offline"
    st.markdown(f"""
<div class="redis-card">
  <div class="redis-inner">
    <span class="redis-title">Redis Cache</span>
    <span class="rbadge rb-i">Backend: {ci.get('backend','—')}</span>
    <span class="rbadge {ok_cls}">{ok_lbl}</span>
    <span class="rbadge rb-i">Keys: {ci.get('keys','—')}</span>
    <span class="rbadge rb-i">Entries: {ci.get('cache_entries',0)}</span>
    <span class="rbadge rb-i">Memory: {ci.get('used_memory','N/A')}</span>
  </div>
</div>""", unsafe_allow_html=True)

    if all_stats:
        tq = sum(s["total_queries"] for s in all_stats.values())
        tc = sum(s["cache_hits"]     for s in all_stats.values())
        ttk= sum(s["tokens_in"]+s["tokens_out"] for s in all_stats.values())
        tc_cost = sum(s["est_cost_usd"] for s in all_stats.values())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Queries", tq)
        c2.metric("Cache Hits",    tc)
        c3.metric("Tokens Used",   f"{ttk:,}")
        c4.metric("API Cost",      f"${tc_cost:.5f}")
        st.divider()
        st.markdown("**Query activity per user**")
        rows = [{"User": u, "Queries": s["total_queries"], "Cache hits": s["cache_hits"],
                 "Cost $": round(s["est_cost_usd"], 6)} for u, s in all_stats.items()]
        st.bar_chart(pd.DataFrame(rows).set_index("User")["Queries"], use_container_width=True, height=220)
    else:
        st.info("No activity recorded yet.")


def _tab_users(all_stats, aname):
    if not all_stats:
        st.info("No activity yet."); return
    rows = [{"User": u, "Queries": s["total_queries"], "Cache hits": s["cache_hits"],
             "Tokens in": s["tokens_in"], "Tokens out": s["tokens_out"],
             "Cost $": round(s["est_cost_usd"], 6), "Today": f"{_today(u)}/{DAILY_LIMIT}"}
            for u, s in sorted(all_stats.items(), key=lambda x: -x[1]["total_queries"])]
    st.dataframe(rows, use_container_width=True)
    st.divider()
    sel = st.selectbox("Reset daily limit for user", [r["User"] for r in rows], key="adm_sel_user")
    if st.button(f"Reset limit for {sel}", type="primary", key="adm_rst"):
        _reset_one(sel); log_admin_action(aname, f"reset:{sel}"); st.success("Done."); st.rerun()


def _tab_search(all_stats, aname, can_reset=True):
    sq = st.text_input("Search by username", placeholder="e.g. arjun", key="asearch")
    if sq.strip():
        _admin_user_detail(sq.strip().lower(), all_stats, aname, can_reset=can_reset)


def _tab_processes():
    col_ref, _ = st.columns([1, 6])
    with col_ref:
        if st.button("Refresh", key="proc_ref"): st.rerun()
    ss = get_system_stats()
    if "error" in ss:
        st.warning(ss["error"])
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("CPU",    f"{ss['cpu_percent']}%")
        c2.metric("RAM",    f"{ss['mem_used_gb']} / {ss['mem_total_gb']} GB", delta=f"{ss['mem_percent']}%")
        c3.metric("Disk",   f"{ss['disk_used_gb']} / {ss['disk_total_gb']} GB")
        c4.metric("Uptime", ss["uptime"])
        st.divider()
        for p in get_python_processes():
            cc = "sp-y" if p["cpu_pct"] > 50 else "sp-g"
            mc = "sp-y" if p["mem_mb"]  > 500 else "sp-b"
            st.markdown(f"""
<div class="proc-card">
  <span class="proc-lbl">{p['label']}</span>
  <span style="font-size:.71rem;color:var(--muted2);margin-left:.5rem;">PID {p['pid']} — {p['status']}</span><br>
  <span class="spill {cc}">CPU {p['cpu_pct']}%</span>
  <span class="spill {mc}">MEM {p['mem_mb']} MB</span>
  <span class="spill sp-g">Started {p['started']}</span>
  <div class="proc-meta">{p['cmd']}</div>
</div>""", unsafe_allow_html=True)


def _tab_mcp():
    agents = get_agent_registry_info()
    if not agents:
        st.info("No agents registered yet — submit a query first.")
    for ag in agents:
        caps = ", ".join(ag.get("capabilities", [])) or "—"
        st.markdown(f"""
<div class="proc-card">
  <span class="proc-lbl">{ag['name']}</span><br>
  <span class="proc-meta">{ag.get('description','')}</span><br>
  <span class="spill sp-b" style="margin-top:.3rem;">Capabilities: {caps}</span>
</div>""", unsafe_allow_html=True)
    st.divider(); st.json(get_cache_info())


def _tab_log():
    for lf in ["vaultiq.log", "safenest.log"]:
        lp = os.path.join(BASE, lf)
        if os.path.exists(lp):
            with open(lp) as f: lines = f.readlines()
            st.caption(f"Last {min(80, len(lines))} lines of {lf}")
            st.code("".join(lines[-80:]), language=None)
            return
    st.caption("No log file yet.")


def _tab_reports(all_stats):
    st.markdown("**Business KPIs**")
    try:
        df_c = _load_customers()
        df_t = _load_txns()
        df_l = _load_loans()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Customers",   len(df_c))
        c2.metric("Total Transactions",len(df_t))
        c3.metric("Active Loans",      len(df_l[df_l["status"]=="active"]) if not df_l.empty else 0)
        c4.metric("AI Queries Today",  sum(_today(u) for u in df_c["username"]) if not df_c.empty else 0)
        st.divider()

        if not df_t.empty:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown("**Transactions by Type**")
                tg = df_t.groupby("type")["amount"].sum().reset_index()
                tg.columns = ["Type","Amount"]
                st.bar_chart(tg.set_index("Type"), use_container_width=True, height=200)
            with col_b:
                st.markdown("**Transaction Status Distribution**")
                sg = df_t["status"].value_counts().reset_index()
                sg.columns = ["Status","Count"]
                st.bar_chart(sg.set_index("Status"), use_container_width=True, height=200)

        if not df_c.empty:
            st.divider()
            st.markdown("**Customer Credit Score Distribution**")
            bins = [(300,600,"Poor"),(600,650,"Average"),(650,700,"Fair"),(700,750,"Good"),(750,900,"Excellent")]
            dist = [{"Rating": lbl, "Customers": len(df_c[(df_c["credit_score"]>=lo)&(df_c["credit_score"]<hi)])}
                    for lo,hi,lbl in bins]
            st.bar_chart(pd.DataFrame(dist).set_index("Rating"), use_container_width=True, height=200)

        if st.session_state.get("mgr_export"):
            csv = df_c.to_csv(index=False).encode()
            st.download_button("Download Customer Report", csv, "vaultiq_customers.csv", "text/csv",
                               type="primary", key="mgr_dl")
            st.session_state["mgr_export"] = False
    except Exception as e:
        st.error(f"Error loading report data: {e}")


def _admin_user_detail(username, all_stats, admin, can_reset=True):
    try:
        df  = _load_customers(); row = df[df["username"] == username]
    except: row = pd.DataFrame()
    if row.empty:
        st.warning(f"No customer found: **{username}**"); return

    c = row.iloc[0]; cid = int(c["customer_id"])
    st.markdown(f"""
<div class="admin-card">
  <h4>{c['name']} ({username})</h4>
  <table class="sn-table">
    <tr><th>Field</th><th>Value</th></tr>
    <tr><td>Customer ID</td><td>{cid}</td></tr>
    <tr><td>Account</td><td>{c.get('account_number','N/A')}</td></tr>
    <tr><td>Branch</td><td>{c.get('branch','N/A')}</td></tr>
    <tr><td>Income</td><td>₹{int(c['income']):,}/mo</td></tr>
    <tr><td>Credit Score</td><td>{int(c['credit_score'])}</td></tr>
    <tr><td>Existing Loans</td><td>{int(c['existing_loans'])}</td></tr>
  </table>
</div>""", unsafe_allow_html=True)

    for csv_name, lbl in [("transactions.csv","Transactions"),("loans.csv","Loans")]:
        try:
            d = pd.read_csv(os.path.join(BASE,"data",csv_name))
            d = d[d["customer_id"] == cid]
            st.markdown(f"**{lbl}**")
            st.dataframe(d.reset_index(drop=True), use_container_width=True) if not d.empty else st.caption("None.")
        except: pass

    s    = all_stats.get(username)
    live = _today(username)
    if s:
        st.markdown(f"""
<div class="admin-card"><h4>AI Usage</h4>
  <table class="sn-table">
    <tr><th>Metric</th><th>Value</th></tr>
    <tr><td>Total Queries</td><td>{s['total_queries']}</td></tr>
    <tr><td>Cache Hits</td><td>{s['cache_hits']}</td></tr>
    <tr><td>Tokens In</td><td>{s['tokens_in']:,}</td></tr>
    <tr><td>Tokens Out</td><td>{s['tokens_out']:,}</td></tr>
    <tr><td>Est. Cost</td><td>${s['est_cost_usd']:.6f}</td></tr>
    <tr><td>Today's Usage</td><td>{live} / {DAILY_LIMIT}</td></tr>
  </table>
</div>""", unsafe_allow_html=True)

    if can_reset and st.button(f"Reset {username}'s daily limit", key=f"rst_{username}"):
        _reset_one(username); log_admin_action(admin, f"reset:{username}"); st.success("Done."); st.rerun()


# ════════════════════════════════════════════════════════════════
#  AI PIPELINE
# ════════════════════════════════════════════════════════════════
def _pipeline(query, cid, username):
    if _detect_other_customer(query, cid) == "BLOCKED":
        log_access_denied(username, cid, -1, query)
        st.session_state.history.insert(0, _note_e(query, "Access restricted — you can only query your own account data.")); return
    cached = cache_get(username, cid, query)
    if cached:
        log_cache_hit(username, query); record_cache_hit(username)
        e = dict(cached); e["from_cache"] = True
        st.session_state.history.insert(0, e); return
    if not _ok(username):
        st.session_state.history.insert(0, _limit_e(query)); return
    with st.spinner("VaultIQ agents collaborating…"):
        try:
            intent, itok = detect_intent(query)
            result       = route(intent, query, cid, st.session_state.logged_in_user)
            if result["access_denied"]:
                log_access_denied(username, cid, cid, query)
                e = _deny_e(query, result["raw_result"]); e["intent"] = intent
                st.session_state.history.insert(0, e); return
            resp, t_in, t_out = format_response(query, result["raw_result"], intent)
            cost = ((itok + t_in) / 1e6) * .59 + (t_out / 1e6) * .79
            record_usage(username, itok + t_in, t_out)
            log_query(username, cid, query, intent, result["agent"], itok + t_in, t_out)
            _inc(username)
            entry = {
                "query": query, "intent": intent, "agent": result["agent"],
                "raw_result": result["raw_result"], "response": resp,
                "mcp_trace": result.get("mcp_trace",[]), "plan": result.get("plan",[]),
                "reflection": result.get("reflection",""), "elapsed_s": result.get("elapsed_s",0),
                "access_denied": False, "from_cache": False, "limit_hit": False, "note": False,
                "tokens_in": itok+t_in, "tokens_out": t_out, "cost": cost,
            }
            cache_set(username, cid, query, entry)
            st.session_state.history.insert(0, entry)
        except Exception as ex:
            log_error(username, str(ex), context="_pipeline"); st.error(str(ex))


def _deny_e(q, msg):
    return {"query":q,"intent":"—","agent":"Authorization Guard","response":msg,"raw_result":msg,
            "mcp_trace":[],"plan":[],"reflection":"","access_denied":True,"from_cache":False,
            "limit_hit":False,"note":False,"tokens_in":0,"tokens_out":0,"cost":0,"elapsed_s":0}
def _limit_e(q):
    return {"query":q,"intent":"—","agent":"—","response":f"Daily AI limit of {DAILY_LIMIT} queries reached.",
            "raw_result":"","mcp_trace":[],"plan":[],"reflection":"","access_denied":False,"from_cache":False,
            "limit_hit":True,"note":False,"tokens_in":0,"tokens_out":0,"cost":0,"elapsed_s":0}
def _note_e(q, msg):
    return {"query":q,"intent":"—","agent":"—","response":msg,"raw_result":"","mcp_trace":[],
            "plan":[],"reflection":"","access_denied":False,"from_cache":False,"limit_hit":False,
            "note":True,"tokens_in":0,"tokens_out":0,"cost":0,"elapsed_s":0}


def _render_resp(item):
    if item.get("limit_hit"):
        st.markdown(f'<div class="limit-card"><div class="limit-title">Daily Limit Reached</div><div class="limit-body">{item["response"]}</div></div>', unsafe_allow_html=True); return
    if item.get("note"):
        st.info(item["response"]); return
    if item.get("access_denied"):
        st.markdown(f'<div class="deny-card"><div class="deny-title">Access Restricted</div><div class="deny-body">{item["response"]}</div></div>', unsafe_allow_html=True); return

    ilbl    = INTENT_LABELS.get(item["intent"], item["intent"])
    cache_b = '<span class="pill p-cache">Cached</span>' if item.get("from_cache") else ""
    mcp_n   = len(item.get("mcp_trace",[]))
    mcp_b   = f'<span class="pill p-mcp">MCP ×{mcp_n}</span>' if mcp_n else ""
    el      = item.get("elapsed_s", 0)
    t_b     = f'<span class="pill p-time">{el}s</span>' if el else ""
    st.markdown(f"""
<div class="resp-card">
  <div class="resp-q">{item['query']}</div>
  <div class="resp-body">{item['response']}</div>
  <div class="resp-meta">
    <span class="pill p-agent">{item['agent']}</span>
    <span class="pill p-intent">{ilbl}</span>
    {cache_b}{mcp_b}{t_b}
  </div>
</div>""", unsafe_allow_html=True)
    if not item.get("from_cache"):
        if item.get("plan"):
            with st.expander(f"Agent Plan — {len(item['plan'])} steps"):
                for i, s in enumerate(item["plan"], 1): st.markdown(f"**{i}.** {s}")
                if item.get("reflection"): st.markdown(f"**Reflection:** {item['reflection']}")
        if item.get("mcp_trace"):
            with st.expander(f"MCP Trace — {len(item['mcp_trace'])} messages"):
                for msg in item["mcp_trace"]:
                    mt = msg.get("msg_type",""); sender = msg.get("sender","?"); pl = msg.get("payload",{})
                    if mt == "consult_request":
                        st.markdown(f'<div class="mcp-msg"><span class="mcp-sender">{sender}</span><span class="mcp-type">→ {msg.get("receiver","?")}</span><div class="mcp-pay">{pl.get("question","")[:140]}</div></div>', unsafe_allow_html=True)
                    elif mt == "consult_response":
                        st.markdown(f'<div class="mcp-msg mcp-resp"><span class="mcp-sender">{sender}</span><span class="mcp-type">response</span><div class="mcp-pay">{pl.get("answer","")[:220]}</div></div>', unsafe_allow_html=True)
                    elif mt == "plan":
                        st.markdown(f"**Plan** from `{sender}`")
                        for s in pl.get("steps",[]): st.markdown(f"  — {s}")
                    elif mt == "reflect":
                        st.markdown(f"**Reflection** `{sender}`: {pl.get('reflection','')}")
                    elif mt == "broadcast":
                        st.caption(f"Broadcast `{sender}`: {pl.get('message','')}")
                    elif mt == "error":
                        st.warning(f"MCP error `{sender}`: {pl.get('error','')}")
        with st.expander("Raw agent output"):
            st.code(item.get("raw_result",""), language=None)


# ── Cross-customer guard ─────────────────────────────────────────
def _render_resp(item):
    if item.get("limit_hit"):
        st.markdown(f'<div class="limit-card"><div class="limit-title">Daily Limit Reached</div><div class="limit-body">{item["response"]}</div></div>', unsafe_allow_html=True); return
    if item.get("note"):
        st.info(item["response"]); return
    if item.get("access_denied"):
        st.markdown(f'<div class="deny-card"><div class="deny-title">Access Restricted</div><div class="deny-body">{item["response"]}</div></div>', unsafe_allow_html=True); return

    ilbl = INTENT_LABELS.get(item["intent"], item["intent"])
    cache_b = '<span class="pill p-cache">Cached</span>' if item.get("from_cache") else ""
    mcp_n = len(item.get("mcp_trace", []))
    mcp_b = f'<span class="pill p-mcp">MCP x{mcp_n}</span>' if mcp_n else ""
    el = item.get("elapsed_s", 0)
    t_b = f'<span class="pill p-time">{el}s</span>' if el else ""

    st.markdown(f"""
<div class="resp-card">
  <div class="resp-q">{item['query']}</div>
  <div class="resp-body">{item['response']}</div>
  <div class="resp-meta">
    <span class="pill p-agent">{item['agent']}</span>
    <span class="pill p-intent">{ilbl}</span>
    {cache_b}{mcp_b}{t_b}
  </div>
</div>""", unsafe_allow_html=True)


def _detect_other_customer(query, cid):
    STOP = {
        "why","was","what","when","how","the","my","is","are","do","did","can","show","check",
        "get","tell","give","find","account","transaction","loan","blocked","declined","charged",
        "card","balance","transfer","upi","limit","eligibility","status","compliance","fraud",
        "suspicious","activity","bank","banking","amount","payment","this","that","about","from",
        "for","with","after","before","there","here","please","help","need","want","twice","once",
        "again","still","now","today","yesterday","last","next","has","have","been","too","also",
        "only","just","very","much","more","know","could","would","should","their","them","they",
        "him","her","his","its","and","but","yes","not","any","all","some","each","done","make",
        "take","your","than","then","into","onto","upon","over","under","above","below","like",
        "loan","credit","debit","payment","amount","score","rule","record","data","info","details",
        "history","report","personal","savings","current","fixed","deposit","interest","rate",
    }
    NAME_PREP = {"of","for","about","regarding","on","by","from"}
    try:
        df    = _load_customers()
        own   = df[df["customer_id"] == cid]
        own_t = set()
        if not own.empty:
            own_t = set(str(own.iloc[0]["name"]).lower().split()) | {str(own.iloc[0]["username"]).lower()}
        other_t = set()
        for _, r in df.iterrows():
            if int(r["customer_id"]) == cid: continue
            for p in str(r["name"]).lower().split():
                if len(p) >= 3: other_t.add(p)
            other_t.add(str(r["username"]).lower())
        wl = re.findall(r"[a-z]+", query.lower())
        wo = re.findall(r"[A-Za-z]+", query)
        for w in wo:
            if w[0].isupper() and len(w) >= 3 and w.lower() not in STOP and w.lower() not in own_t and w.lower() in other_t:
                return "BLOCKED"
        for i, w in enumerate(wl):
            if w in NAME_PREP and i + 1 < len(wl):
                nxt = wl[i+1]
                if len(nxt) >= 3 and nxt not in STOP and nxt not in own_t and nxt in other_t:
                    return "BLOCKED"
        for w in wl:
            if w in other_t: return "BLOCKED"
        return None
    except: return None


# ════════════════════════════════════════════════════════════════
#  ROUTER
# ════════════════════════════════════════════════════════════════
u = st.session_state.logged_in_user
if not is_logged_in(u):
    show_login()
elif u["role"] in STAFF_ROLES:
    show_admin()
else:
    show_customer()
