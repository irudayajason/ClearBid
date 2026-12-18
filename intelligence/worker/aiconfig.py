"""D-016: which model a job uses, as chosen in the portal (Administration > AI provider).

The worker asks the hub for the organisation's AI settings at the start of each job (cached for 30 seconds). A remote
provider is used only for the purposes switched on there; otherwise the worker's own local model (Ollama) answers.
The key lives only in memory and is never logged.
"""
import threading
import time

from aiengine.llm import OllamaAdapter, OpenAICompatAdapter

PURPOSES = ("extraction", "summaries", "compliance")


class AIRouter:
    def __init__(self, hub, local: OllamaAdapter | None, ttl_s: float = 30):
        self.hub, self.local, self.ttl = hub, local, ttl_s
        self._cfg, self._at, self._lock = None, 0.0, threading.Lock()

    def config(self) -> dict | None:
        with self._lock:
            if time.time() - self._at > self.ttl:
                try:
                    self._cfg = self.hub.ai_config() if hasattr(self.hub, "ai_config") else None
                except Exception as e:           # hub briefly unreachable: keep the last answer
                    print("ai-config unavailable:", type(e).__name__, flush=True)
                self._at = time.time()
            return self._cfg

    def pick(self, purpose: str):
        """The adapter for this purpose, or None when the organisation switched AI off for it and no local model is set."""
        cfg = self.config()
        if not cfg:
            return self.local
        if not cfg.get(f"use_for_{purpose}", purpose != "compliance"):
            return self.local if purpose != "summaries" else None
        if cfg["provider"] != "ollama" and cfg.get("api_key"):
            return OpenAICompatAdapter(cfg["provider"], cfg["base_url"], cfg["model"], cfg["api_key"], parallel=cfg.get("parallel") or 4)
        if self.local is None:
            return None
        if cfg.get("model") and cfg["model"] != self.local.model:          # a different local model chosen in the portal
            llm = OllamaAdapter(cfg["model"], url=(cfg.get("base_url") or self.local.url))
            llm.DEFAULTS = dict(self.local.DEFAULTS)
            return llm
        return self.local

    def describe(self, llm) -> dict:
        if llm is None:
            return {"provider": None, "model": None}
        return {"provider": getattr(llm, "provider", "ollama"), "model": getattr(llm, "model", "model")}
