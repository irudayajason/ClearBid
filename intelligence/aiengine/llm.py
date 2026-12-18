"""LLM client and adapters (T-201, ADR-009). The local runtime (Ollama) and, since D-016, any OpenAI-compatible API
(Sarvam, Groq, Gemini). Which one a job uses is chosen in the portal (Administration > AI provider); remote use stays
optional (SF-08) and the local model remains the default.

generate_json asks the runtime to constrain output to a JSON schema and returns the parsed object with
measured statistics. Validation (Pydantic, quote and number checks) is the caller's job: see validate.py.
"""
import json
import time
from dataclasses import dataclass, field
from typing import Protocol

import requests


@dataclass
class GenStats:
    model: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    load_s: float = 0.0
    prompt_s: float = 0.0
    gen_s: float = 0.0
    wall_s: float = 0.0
    valid_json: bool = False
    raw: str = ""
    options: dict = field(default_factory=dict)

    @property
    def tokens_per_s(self) -> float:
        return self.output_tokens / self.gen_s if self.gen_s else 0.0


class LLMAdapter(Protocol):
    name: str

    def generate_json(self, system: str, prompt: str, schema: dict, options: dict | None = None) -> tuple[dict | None, GenStats]: ...


class OllamaAdapter:
    name = "ollama"
    DEFAULTS = {"temperature": 0.0, "seed": 7, "num_ctx": 8192}

    def __init__(self, model: str, url: str = "http://127.0.0.1:11434", timeout: float = 900, think: bool | None = False):
        self.model, self.url, self.timeout, self.think = model, url, timeout, think

    def version(self) -> str:
        return requests.get(f"{self.url}/api/version", timeout=10).json()["version"]

    def unload(self):
        requests.post(f"{self.url}/api/generate", json={"model": self.model, "keep_alive": 0}, timeout=60)

    def generate_json(self, system, prompt, schema, options=None):
        opts = {**self.DEFAULTS, **(options or {})}
        body = {"model": self.model, "stream": False, "format": schema, "options": opts,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if self.think is not None:
            body["think"] = self.think
        t0 = time.time()
        r = requests.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)
        r.raise_for_status()
        d = r.json()
        raw = d.get("message", {}).get("content", "")
        st = GenStats(self.model, d.get("prompt_eval_count", 0), d.get("eval_count", 0), d.get("load_duration", 0) / 1e9,
                      d.get("prompt_eval_duration", 0) / 1e9, d.get("eval_duration", 0) / 1e9, time.time() - t0, raw=raw, options=opts)
        try:
            obj = json.loads(raw)
            st.valid_json = True
        except json.JSONDecodeError:
            obj = None
        return obj, st


class AIProviderError(Exception):
    """A provider answer no retry will fix (no credit left, key refused, unknown model): the job fails with this text."""
    fatal = True


SCHEMA_HINT = "\nAnswer with one JSON object only, matching this JSON Schema:\n"


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
        raw = raw.rsplit("```", 1)[0]
    return raw.strip()


class OpenAICompatAdapter:
    """POST {base_url}/chat/completions with a JSON-schema response format (falls back to json_object plus the schema
    in the prompt when a provider does not take json_schema). Temperature 0. Retries rate limits and server errors."""
    name = "api"
    MAX_TOKENS = 4096                    # Sarvam's cap; enough for one window's answer

    def __init__(self, provider: str, base_url: str, model: str, api_key: str, parallel: int = 4, timeout: float = 180,
                 max_retries: int = 5):
        self.provider, self.url, self.model, self._key = provider, base_url.rstrip("/"), model, api_key
        self.parallel, self.timeout, self.max_retries = parallel, timeout, max_retries
        self._schema_ok = True           # flips to False after the provider refuses response_format json_schema

    def __repr__(self):                  # never print the key
        return f"OpenAICompatAdapter({self.provider}, {self.model})"

    def version(self) -> str:
        return f"{self.provider} api"

    def _headers(self) -> dict:
        h = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        if self.provider == "sarvam":
            h["api-subscription-key"] = self._key
        return h

    def _body(self, system, prompt, schema, max_tokens):
        sys_text = system if self._schema_ok else system + SCHEMA_HINT + json.dumps(schema)
        b = {"model": self.model, "temperature": 0, "max_tokens": max_tokens,
             "messages": [{"role": "system", "content": sys_text}, {"role": "user", "content": prompt}],
             "response_format": ({"type": "json_schema", "json_schema": {"name": "answer", "schema": schema, "strict": False}}
                                 if self._schema_ok else {"type": "json_object"})}
        if self.provider == "sarvam":
            b["reasoning_effort"] = None             # thinking off: answers come faster and cost fewer tokens
        elif self.provider == "groq" and "gpt-oss" in self.model:
            b["reasoning_effort"] = "low"
        return b

    def generate_json(self, system, prompt, schema, options=None):
        opts = options or {}
        max_tokens = min(int(opts.get("num_predict") or self.MAX_TOKENS), self.MAX_TOKENS)
        t0 = time.time()
        for attempt in range(self.max_retries + 1):
            try:
                r = requests.post(f"{self.url}/chat/completions", headers=self._headers(),
                                  json=self._body(system, prompt, schema, max_tokens), timeout=self.timeout)
            except requests.RequestException as e:
                if attempt >= self.max_retries:
                    raise
                time.sleep(min(2 ** attempt, 30))
                continue
            if r.status_code == 400 and self._schema_ok and "response_format" in r.text:
                self._schema_ok = False                  # this provider wants json_object; ask again that way
                continue
            if r.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                wait = r.headers.get("retry-after")
                time.sleep(float(wait) if wait and wait.replace(".", "", 1).isdigit() else min(2 ** (attempt + 1), 60))
                continue
            if r.status_code == 402:
                raise AIProviderError(f"{self.provider}: no credit left on the API account. Top up, or switch to the local model.")
            if r.status_code in (401, 403):
                raise AIProviderError(f"{self.provider}: the API key was refused. Enter it again under Administration > AI provider.")
            if r.status_code == 404:
                raise AIProviderError(f"{self.provider}: model '{self.model}' or the address was not found.")
            r.raise_for_status()
            break
        d = r.json()
        msg = (d.get("choices") or [{}])[0].get("message") or {}
        raw = msg.get("content") or ""
        usage = d.get("usage") or {}
        wall = time.time() - t0
        st = GenStats(self.model, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), 0.0, 0.0, wall, wall,
                      raw=raw, options={"max_tokens": max_tokens, "provider": self.provider})
        try:
            obj = json.loads(_strip_fences(raw))
            st.valid_json = isinstance(obj, dict)
        except json.JSONDecodeError:
            obj = None
        if (d.get("choices") or [{}])[0].get("finish_reason") == "length":
            st.valid_json = False                        # cut off: ask_split asks again in halves
        return (obj if st.valid_json else None), st
