from collections import deque
from collections.abc import Callable, Hashable
from time import monotonic


class SlidingWindowRateLimiter:
    """Per-process sliding-window limiter for public endpoints (RS-08).

    Keys whose window has expired are purged at most once per window, so memory
    is bounded by the clients seen during the last window rather than by every
    client seen since the process started.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[Hashable, deque[float]] = {}
        self._last_purge = clock()

    def allow(self, key: Hashable) -> bool:
        now = self._clock()
        if now - self._last_purge >= self.window_seconds:
            self._purge(now)
        recent = self._hits.setdefault(key, deque())
        while recent and now - recent[0] > self.window_seconds:
            recent.popleft()
        if len(recent) >= self.limit:
            return False
        recent.append(now)
        return True

    def clear(self) -> None:
        self._hits.clear()

    def __len__(self) -> int:
        return len(self._hits)

    def _purge(self, now: float) -> None:
        expired = [
            key
            for key, recent in self._hits.items()
            if not recent or now - recent[-1] > self.window_seconds
        ]
        for key in expired:
            del self._hits[key]
        self._last_purge = now
