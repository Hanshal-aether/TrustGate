"""Pick a local first name for the AI sharing agent, by country (and optionally language).

Rules: the name is only a friendly label. The agent is ALWAYS signed as an AI assistant
(see signature()); it is never presented as a human. Selection is deterministic per seed
(use the case id), so the same case always gets the same name.
"""
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

_DATA = Path(__file__).parent / "data" / "agent_names.json"


@lru_cache(maxsize=1)
def _pools() -> dict:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def country_from_ip(ip: str | None) -> str | None:
    """Optional offline GeoIP (MaxMind GeoLite2 file). Returns None if not configured/failed."""
    path = os.getenv("GEOIP_DB_PATH")
    if not path or not ip:
        return None
    try:
        import geoip2.database  # optional dependency
        with geoip2.database.Reader(path) as r:
            return r.country(ip).country.iso_code
    except Exception:
        return None


def pick_agent_name(country: str | None = None, language: str | None = None, seed: str = "") -> str:
    """country: ISO-3166 alpha-2 ('IN'); language: e.g. 'te' (only used with IN)."""
    pools = _pools()
    cc = (country or "").strip().upper()
    lang = (language or "").strip().lower()
    key = f"{cc}-{lang}" if cc and lang and f"{cc}-{lang}" in pools else (cc if cc in pools else "INTL")
    names = pools[key]
    h = int(hashlib.sha256(f"{seed}|{key}".encode()).hexdigest(), 16)
    return names[h % len(names)]


def signature(name: str, company: str | None = None) -> str:
    """Fixed closing line, added by code (not by the model). Always says it is an AI."""
    return f"{name}, AI assistant" + (f" at {company}" if company else "")
