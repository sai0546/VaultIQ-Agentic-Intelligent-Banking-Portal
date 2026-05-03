"""
utils/process_monitor.py
========================
System and process monitoring utilities for the admin dashboard.
Uses psutil to report CPU, memory, and relevant running processes.
"""

from __future__ import annotations
import os
import time
from datetime import datetime


def _safe_import_psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def get_system_stats() -> dict:
    psutil = _safe_import_psutil()
    if psutil is None:
        return {"error": "psutil not installed"}
    try:
        cpu_pct  = psutil.cpu_percent(interval=0.5)
        mem      = psutil.virtual_memory()
        disk     = psutil.disk_usage("/")
        boot_ts  = psutil.boot_time()
        uptime_s = int(time.time() - boot_ts)
        h, rem   = divmod(uptime_s, 3600)
        m        = rem // 60
        return {
            "cpu_percent":    cpu_pct,
            "mem_total_gb":   round(mem.total  / 1e9, 1),
            "mem_used_gb":    round(mem.used   / 1e9, 1),
            "mem_percent":    mem.percent,
            "disk_total_gb":  round(disk.total / 1e9, 1),
            "disk_used_gb":   round(disk.used  / 1e9, 1),
            "disk_percent":   disk.percent,
            "uptime":         f"{h}h {m}m",
            "timestamp":      datetime.now().strftime("%H:%M:%S"),
        }
    except Exception as e:
        return {"error": str(e)}


def get_python_processes() -> list[dict]:
    psutil = _safe_import_psutil()
    if psutil is None:
        return []
    procs = []
    try:
        for p in psutil.process_iter(["pid", "name", "cmdline", "cpu_percent",
                                       "memory_info", "status", "create_time"]):
            try:
                info = p.info
                cmd  = " ".join(info.get("cmdline") or [])
                if not cmd:
                    continue
                # Only show Python / Streamlit processes
                if "python" not in cmd.lower() and "streamlit" not in cmd.lower():
                    continue
                created = datetime.fromtimestamp(info["create_time"]).strftime("%H:%M:%S")
                mem_mb  = round((info["memory_info"].rss if info["memory_info"] else 0) / 1e6, 1)
                label   = _label_process(cmd)
                procs.append({
                    "pid":     info["pid"],
                    "label":   label,
                    "status":  info["status"],
                    "cpu_pct": info["cpu_percent"],
                    "mem_mb":  mem_mb,
                    "started": created,
                    "cmd":     cmd[:90],
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    except Exception:
        pass
    return sorted(procs, key=lambda x: x["mem_mb"], reverse=True)


def _label_process(cmd: str) -> str:
    cmd_l = cmd.lower()
    if "streamlit" in cmd_l:
        return "Streamlit Web Server"
    if "app.py" in cmd_l:
        return "SafeNest App"
    if "uvicorn" in cmd_l:
        return "Uvicorn ASGI"
    if "redis" in cmd_l:
        return "Redis Server"
    if "torch" in cmd_l or "transformers" in cmd_l:
        return "ML / Embedding Model"
    if "python" in cmd_l:
        return "Python Process"
    return "Unknown"


def get_agent_registry_info() -> list[dict]:
    """Return current registered agents from the MCP registry."""
    try:
        from mcp.registry import registry
        return registry.list_agents()
    except Exception:
        return []
