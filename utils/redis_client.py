"""
utils/redis_client.py
=====================
Manages the Redis connection.  Tries a real Redis server first; falls back to
fakeredis (in-process) if the server is unavailable.  Either way the rest of
the codebase gets the same interface.
"""

from __future__ import annotations
import os
import json
import logging
import time
from fnmatch import fnmatch

logger = logging.getLogger("safenest")

_client = None
_using_fake = False
_backend_name = "unknown"


class _MemoryRedis:
    """Small in-process Redis-like fallback for local development."""

    def __init__(self):
        self._kv: dict[str, str] = {}
        self._hashes: dict[str, dict[str, str]] = {}
        self._expires: dict[str, float] = {}

    def _purge_expired(self):
        now = time.time()
        expired = [k for k, ts in self._expires.items() if ts <= now]
        for key in expired:
            self._expires.pop(key, None)
            self._kv.pop(key, None)
            self._hashes.pop(key, None)

    def ping(self):
        self._purge_expired()
        return True

    def setex(self, key: str, ttl_seconds: int, value: str):
        self._purge_expired()
        self._kv[key] = value
        self._expires[key] = time.time() + ttl_seconds
        return True

    def get(self, key: str):
        self._purge_expired()
        return self._kv.get(key)

    def delete(self, *keys: str):
        self._purge_expired()
        count = 0
        for key in keys:
            existed = key in self._kv or key in self._hashes
            self._kv.pop(key, None)
            self._hashes.pop(key, None)
            self._expires.pop(key, None)
            count += int(existed)
        return count

    def keys(self, pattern: str):
        self._purge_expired()
        all_keys = set(self._kv) | set(self._hashes)
        return sorted(k for k in all_keys if fnmatch(k, pattern))

    def incrby(self, key: str, amount: int = 1):
        self._purge_expired()
        cur = int(self._kv.get(key, "0"))
        cur += amount
        self._kv[key] = str(cur)
        return cur

    def hset(self, key: str, field: str | None = None, value: str | None = None,
             mapping: dict[str, str] | None = None):
        self._purge_expired()
        bucket = self._hashes.setdefault(key, {})
        if mapping is not None:
            bucket.update(mapping)
            return len(mapping)
        if field is not None:
            bucket[field] = value if value is not None else ""
            return 1
        return 0

    def hget(self, key: str, field: str):
        self._purge_expired()
        return self._hashes.get(key, {}).get(field)

    def hgetall(self, key: str):
        self._purge_expired()
        return dict(self._hashes.get(key, {}))

    def expire(self, key: str, ttl_seconds: int):
        self._purge_expired()
        if key in self._kv or key in self._hashes:
            self._expires[key] = time.time() + ttl_seconds
            return True
        return False

    def info(self):
        self._purge_expired()
        return {}

    def dbsize(self):
        self._purge_expired()
        return len(set(self._kv) | set(self._hashes))


def get_client():
    """Return a connected Redis client (real or fake)."""
    global _client, _using_fake, _backend_name

    if _client is not None:
        return _client

    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

    # ── Try real Redis ──────────────────────────────────────────
    try:
        import redis
        r = redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=2)
        r.ping()
        _client     = r
        _using_fake = False
        _backend_name = "redis"
        logger.info("REDIS | Connected to real Redis at %s", redis_url)
        return _client
    except Exception as e:
        logger.warning("REDIS | Real Redis unavailable (%s), using fakeredis", e)

    # ── Fall back to fakeredis ──────────────────────────────────
    try:
        import fakeredis
        _client     = fakeredis.FakeRedis(decode_responses=True)
        _using_fake = True
        _backend_name = "fakeredis"
        logger.info("REDIS | Using fakeredis (in-process)")
        return _client
    except Exception as e2:
        logger.error("REDIS | fakeredis also failed: %s", e2)
        _client = _MemoryRedis()
        _using_fake = True
        _backend_name = "memory"
        logger.warning("REDIS | Falling back to in-memory cache backend")
        return _client


def is_using_fake() -> bool:
    get_client()
    return _using_fake


def redis_set(key: str, value: dict, ttl_seconds: int = 86400) -> bool:
    try:
        r = get_client()
        r.setex(key, ttl_seconds, json.dumps(value))
        return True
    except Exception as e:
        logger.error("REDIS | set error: %s", e)
        return False


def redis_get(key: str) -> dict | None:
    try:
        r = get_client()
        raw = r.get(key)
        return json.loads(raw) if raw else None
    except Exception as e:
        logger.error("REDIS | get error: %s", e)
        return None


def redis_delete(key: str) -> bool:
    try:
        get_client().delete(key)
        return True
    except Exception:
        return False


def redis_keys(pattern: str) -> list[str]:
    try:
        return get_client().keys(pattern)
    except Exception:
        return []


def redis_incr(key: str, amount: int = 1) -> int:
    try:
        return get_client().incrby(key, amount)
    except Exception:
        return 0


def redis_hset(key: str, field: str, value: str) -> bool:
    try:
        get_client().hset(key, field, value)
        return True
    except Exception:
        return False


def redis_hget(key: str, field: str) -> str | None:
    try:
        return get_client().hget(key, field)
    except Exception:
        return None


def redis_hgetall(key: str) -> dict:
    try:
        return get_client().hgetall(key) or {}
    except Exception:
        return {}


def redis_flush_pattern(pattern: str) -> int:
    try:
        keys = redis_keys(pattern)
        if keys:
            get_client().delete(*keys)
        return len(keys)
    except Exception:
        return 0


def connection_info() -> dict:
    try:
        r = get_client()
        info = r.info() if _backend_name == "redis" else {}
        return {
            "backend":     _backend_name,
            "connected":   True,
            "used_memory": info.get("used_memory_human", "N/A"),
            "keys":        r.dbsize() if hasattr(r, "dbsize") else 0,
        }
    except Exception:
        return {"backend": "unknown", "connected": False}
