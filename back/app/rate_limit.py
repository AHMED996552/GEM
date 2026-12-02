"""Short-window request limiting for the public chat boundary."""
from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta


class SlidingWindowRateLimiter:
    """Allow a fixed number of requests per caller within a rolling window."""

    def __init__(
        self, *, limit: int, window_seconds: int, clock: Callable[[], datetime] | None = None
    ) -> None:
        self._limit = limit
        self._window = timedelta(seconds=window_seconds)
        self._clock = clock or (lambda: datetime.now(UTC))
        self._requests: defaultdict[str, deque[datetime]] = defaultdict(deque)

    def check(self, key: str) -> int | None:
        """Record an allowed request, or return seconds until the next slot opens."""
        now = self._clock()
        requests = self._requests[key]
        threshold = now - self._window
        while requests and requests[0] <= threshold:
            requests.popleft()
        if len(requests) < self._limit:
            requests.append(now)
            return None
        return max(1, int((requests[0] + self._window - now).total_seconds()))

    def clear(self) -> None:
        """Clear state for isolated tests and application shutdown hooks."""
        self._requests.clear()
