"""
utils/cache.py
==============
Redis-backed query cache with in-process fallback.
Cache key = SHA-256 of (username + customer_id + normalised_query).
User stats are stored as Redis hashes under  stats:<username>.
"""

from __future__ import annotations
import hashlib
from utils.redis_client import (
    redis_get, redis_set, redis_delete,
    redis_keys, redis_flush_pattern,
    redis_hset, redis_hget, redis_hgetall,
    get_client, connection_info,
)

CACHE_TTL = 86_400          # 24 hours
STATS_TTL = 30 * 86_400     # 30 days
CACHE_NS  = "snc:"          # safenest-cache
STATS_NS  = "sns:"          # safenest-stats


# ── Key builders ───────────────────────────────────────────────
def _cache_key(username: str, customer_id: int, query: str) -> str:
    raw = f"{username}:{customer_id}:{query.strip().lower()}"
    return CACHE_NS + hashlib.sha256(raw.encode()).hexdigest()[:16]

def _stats_key(username: str) -> str:
    return STATS_NS + username


# ── Cache CRUD ─────────────────────────────────────────────────
def get(username: str, customer_id: int, query: str) -> dict | None:
    return redis_get(_cache_key(username, customer_id, query))


def set(username: str, customer_id: int, query: str, result: dict) -> str:
    key = _cache_key(username, customer_id, query)
    redis_set(key, result, ttl_seconds=CACHE_TTL)
    return key


def clear_cache():
    keys = redis_keys(CACHE_NS + "*")
    if keys:
        get_client().delete(*keys)


def cache_size() -> int:
    return len(redis_keys(CACHE_NS + "*"))


# ── Stats ──────────────────────────────────────────────────────
def _get_stats(username: str) -> dict:
    raw = redis_hgetall(_stats_key(username))
    if not raw:
        return {"total_queries": 0, "cache_hits": 0,
                "tokens_in": 0, "tokens_out": 0, "est_cost_usd": 0.0}
    return {
        "total_queries": int(raw.get("total_queries", 0)),
        "cache_hits":    int(raw.get("cache_hits", 0)),
        "tokens_in":     int(raw.get("tokens_in", 0)),
        "tokens_out":    int(raw.get("tokens_out", 0)),
        "est_cost_usd":  float(raw.get("est_cost_usd", 0.0)),
    }


def _save_stats(username: str, stats: dict):
    key = _stats_key(username)
    r   = get_client()
    r.hset(key, mapping={k: str(v) for k, v in stats.items()})
    r.expire(key, STATS_TTL)


def record_usage(username: str, tokens_in: int, tokens_out: int):
    s = _get_stats(username)
    s["total_queries"] += 1
    s["tokens_in"]     += tokens_in
    s["tokens_out"]    += tokens_out
    s["est_cost_usd"]  += (tokens_in / 1_000_000) * 0.59 + (tokens_out / 1_000_000) * 0.79
    _save_stats(username, s)


def record_cache_hit(username: str):
    s = _get_stats(username)
    s["total_queries"] += 1
    s["cache_hits"]    += 1
    _save_stats(username, s)


def get_user_stats(username: str) -> dict:
    return _get_stats(username)


def get_all_user_stats() -> dict:
    keys = redis_keys(STATS_NS + "*")
    out  = {}
    for key in keys:
        uname = key[len(STATS_NS):]
        out[uname] = _get_stats(uname)
    return out


def get_cache_info() -> dict:
    return {
        **connection_info(),
        "cache_entries": cache_size(),
    }
