"""
Short-lived memoisation for expensive, read-only computations (signal scans,
market sentiment, the dashboard). On Render's free plan the API has a fraction
of a CPU, and these results only change every few seconds anyway, so many
visitors share one computation instead of each paying for their own.

Only one caller computes a missing entry; concurrent callers for the same key
wait for it instead of repeating the work.
"""
from __future__ import annotations

import functools
import threading
import time
from typing import Any, Callable

_GLOBAL_LOCK = threading.Lock()


def ttl_cache(seconds: float, key: Callable[..., Any] | None = None):
    def deco(fn):
        store: dict[Any, tuple[float, Any]] = {}
        locks: dict[Any, threading.Lock] = {}

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            k = key(*args, **kwargs) if key else (args, tuple(sorted(kwargs.items())))
            hit = store.get(k)
            now = time.monotonic()
            if hit and hit[0] > now:
                return hit[1]
            with _GLOBAL_LOCK:
                lock = locks.setdefault(k, threading.Lock())
            with lock:
                hit = store.get(k)                    # another caller may have filled it
                if hit and hit[0] > time.monotonic():
                    return hit[1]
                value = fn(*args, **kwargs)
                store[k] = (time.monotonic() + seconds, value)
                if len(store) > 256:                  # drop expired entries
                    for kk in [kk for kk, (exp, _) in store.items() if exp <= time.monotonic()]:
                        store.pop(kk, None)
                return value

        wrapper.cache_clear = store.clear            # type: ignore[attr-defined]
        return wrapper
    return deco
