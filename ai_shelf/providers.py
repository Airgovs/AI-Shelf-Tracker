"""Clients for the AI assistants.

Each provider sends one shopper question and returns the answer text plus the
sources the assistant cited. Request building and response parsing are kept in
separate functions so parsing can be unit-tested without calling any API.

API formats change; if a provider returns an error, check its docs and adjust
the request body or the model name in config/providers.yaml.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import requests


@dataclass
class Answer:
    text: str
    citations: list[dict] = field(default_factory=list)  # [{"url": ..., "title": ...}]
    raw_model: str = ""


class ProviderError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Response parsers (pure functions, tested in tests/test_providers.py)
# --------------------------------------------------------------------------- #

def parse_openai(data: dict) -> Answer:
    """OpenAI Responses API."""
    texts, cites = [], []
    for item in data.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text":
                texts.append(part.get("text", ""))
                for ann in part.get("annotations", []) or []:
                    if ann.get("type") == "url_citation" and ann.get("url"):
                        cites.append({"url": ann["url"], "title": ann.get("title", "")})
    return Answer("\n".join(texts).strip(), _dedupe(cites), data.get("model", ""))


def parse_anthropic(data: dict) -> Answer:
    """Anthropic Messages API (with or without the web search tool)."""
    texts, cites = [], []
    for block in data.get("content", []):
        if block.get("type") == "text":
            texts.append(block.get("text", ""))
            for c in block.get("citations", []) or []:
                if c.get("url"):
                    cites.append({"url": c["url"], "title": c.get("title", "")})
    return Answer("".join(texts).strip(), _dedupe(cites), data.get("model", ""))


def parse_gemini(data: dict) -> Answer:
    """Google Gemini generateContent (with or without Google Search grounding)."""
    texts, cites = [], []
    candidates = data.get("candidates") or []
    if candidates:
        cand = candidates[0]
        for part in (cand.get("content") or {}).get("parts", []) or []:
            if "text" in part:
                texts.append(part["text"])
        meta = cand.get("groundingMetadata") or {}
        for chunk in meta.get("groundingChunks", []) or []:
            web = chunk.get("web") or {}
            if web.get("uri"):
                # Grounding links are often redirect URLs; the title usually holds
                # the real domain (e.g. "gq-magazine.co.uk"), so keep both.
                cites.append({"url": web["uri"], "title": web.get("title", "")})
    return Answer("".join(texts).strip(), _dedupe(cites), data.get("modelVersion", ""))


def parse_perplexity(data: dict) -> Answer:
    """Perplexity chat completions."""
    text = ""
    choices = data.get("choices") or []
    if choices:
        text = (choices[0].get("message") or {}).get("content", "") or ""
    cites = []
    for r in data.get("search_results", []) or []:
        if r.get("url"):
            cites.append({"url": r["url"], "title": r.get("title", "")})
    if not cites:
        for url in data.get("citations", []) or []:
            if isinstance(url, str):
                cites.append({"url": url, "title": ""})
    return Answer(text.strip(), _dedupe(cites), data.get("model", ""))


def _dedupe(cites: list[dict]) -> list[dict]:
    seen, out = set(), []
    for c in cites:
        if c["url"] not in seen:
            seen.add(c["url"])
            out.append(c)
    return out


# --------------------------------------------------------------------------- #
# HTTP clients
# --------------------------------------------------------------------------- #

def _post(url: str, headers: dict, body: dict, timeout: int = 120, retries: int = 3) -> dict:
    last_err = None
    for attempt in range(retries):
        try:
            resp = requests.post(url, headers=headers, json=body, timeout=timeout)
        except requests.RequestException as exc:
            last_err = str(exc)
        else:
            if resp.status_code == 200:
                return resp.json()
            last_err = f"HTTP {resp.status_code}: {resp.text[:300]}"
            if resp.status_code not in (429, 500, 502, 503, 504, 529):
                break  # not worth retrying (bad key, bad model name, bad request)
            if "insufficient_quota" in resp.text or "credit" in resp.text.lower():
                break  # out of credit: retrying won't help
        time.sleep(2 ** attempt * 2)
    raise ProviderError(last_err or "unknown error")


def ask_openai(prompt: str, cfg: dict, key: str) -> Answer:
    body = {"model": cfg["model"], "input": prompt}
    if cfg.get("web_search"):
        body["tools"] = [{"type": "web_search"}]
    data = _post(
        "https://api.openai.com/v1/responses",
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        body,
    )
    return parse_openai(data)


def ask_anthropic(prompt: str, cfg: dict, key: str) -> Answer:
    body = {
        "model": cfg["model"],
        "max_tokens": 1500,
        "messages": [{"role": "user", "content": prompt}],
    }
    if cfg.get("web_search"):
        body["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]
    data = _post(
        "https://api.anthropic.com/v1/messages",
        {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        body,
    )
    return parse_anthropic(data)


def ask_gemini(prompt: str, cfg: dict, key: str) -> Answer:
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if cfg.get("web_search"):
        body["tools"] = [{"google_search": {}}]
    data = _post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['model']}:generateContent",
        {"x-goog-api-key": key, "Content-Type": "application/json"},
        body,
    )
    return parse_gemini(data)


def ask_perplexity(prompt: str, cfg: dict, key: str) -> Answer:
    body = {"model": cfg["model"], "messages": [{"role": "user", "content": prompt}]}
    data = _post(
        "https://api.perplexity.ai/chat/completions",
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        body,
    )
    return parse_perplexity(data)


CLIENTS = {
    "openai": ask_openai,
    "anthropic": ask_anthropic,
    "gemini": ask_gemini,
    "perplexity": ask_perplexity,
}

DISPLAY_NAMES = {
    "openai": "ChatGPT (OpenAI)",
    "anthropic": "Claude (Anthropic)",
    "gemini": "Gemini (Google)",
    "perplexity": "Perplexity",
    "google_ai": "Google AI Mode",
}


def enabled_providers(providers_cfg: dict, require_keys: bool = True) -> dict[str, dict]:
    """Return enabled providers, with their API key attached.

    Providers whose key is missing are skipped with a warning when require_keys is True.
    """
    out = {}
    for name, cfg in providers_cfg.items():
        if not cfg.get("enabled", True):
            continue
        if name not in CLIENTS:
            print(f"  ! Unknown provider '{name}' in providers.yaml, skipping")
            continue
        key = os.environ.get(cfg.get("api_key_env", ""), "")
        if require_keys and not key:
            print(f"  ! {DISPLAY_NAMES[name]}: no API key in ${cfg.get('api_key_env')}, skipping")
            continue
        out[name] = {**cfg, "_key": key}
    return out
