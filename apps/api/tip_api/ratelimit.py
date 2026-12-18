"""Login rate limit (P8, decision D-015). In memory, per hub process (the hub runs one process in R1).

Failed sign-ins are counted per (client address, email) and per client address within a sliding window. Past the
limit, sign-in answers 429 with Retry-After until the oldest counted failure leaves the window; a success clears the
count for that email. The response does not say whether the email exists.
"""
import threading
import time
from collections import deque

from .errors import ApiError


class LoginLimiter:
    def __init__(self, per_email: int = 5, per_address: int = 30, window_s: int = 900, clock=time.monotonic):
        self.per_email, self.per_address, self.window, self.clock = per_email, per_address, window_s, clock
        self._fails: dict[tuple, deque] = {}
        self._lock = threading.Lock()

    def _trim(self, key, now):
        q = self._fails.get(key)
        while q and now - q[0] >= self.window:
            q.popleft()
        if q is not None and not q:
            del self._fails[key]
        return self._fails.get(key)

    def check(self, address: str, email: str):
        now = self.clock()
        with self._lock:
            for key, limit in (((address, email.lower()), self.per_email), ((address, None), self.per_address)):
                q = self._trim(key, now)
                if q and len(q) >= limit:
                    wait = max(1, int(self.window - (now - q[0])) + 1)
                    e = ApiError(429, "E_RATE_LIMITED", "Too many failed sign-ins; try again later")
                    e.headers = {"Retry-After": str(wait)}
                    raise e

    def failed(self, address: str, email: str):
        now = self.clock()
        with self._lock:
            for key in ((address, email.lower()), (address, None)):
                self._fails.setdefault(key, deque()).append(now)

    def succeeded(self, address: str, email: str):
        with self._lock:
            self._fails.pop((address, email.lower()), None)
