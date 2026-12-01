"""Protection against too many requests (one script in a loop, not a real DDoS).

Every AI request keeps the local model busy for up to about 90 seconds, so a few requests
in a loop would block Leftover for everyone. Two limits per kind of request:

- per address: at most `per_minute` requests in the last 60 seconds;
- in total: at most `max_busy` requests at the same time (AI only).

A refused request gets HTTP 429 with a short message.
"""

import time
from collections import deque

from app.config import settings

BUSY = "Leftover is busy with other recipes. Please try again in a minute."
TOO_MANY = "Too many requests from your device. Please wait a minute and try again."


class Limiter:
    def __init__(self, per_minute: int, max_busy: int | None = None) -> None:
        self.per_minute = per_minute
        self.max_busy = max_busy
        self.busy = 0
        self.recent: dict[str, deque[float]] = {}

    def reset(self) -> None:
        self.busy = 0
        self.recent.clear()

    def enter(self, address: str) -> str | None:
        """Counts the request; returns the reason to refuse it, or None if it may run."""
        now = time.monotonic()
        times = self.recent.setdefault(address, deque())
        while times and now - times[0] > 60:
            times.popleft()
        if len(times) >= self.per_minute:
            return TOO_MANY
        if self.max_busy is not None and self.busy >= self.max_busy:
            return BUSY
        times.append(now)
        if len(self.recent) > 1000:  # forget addresses with nothing in the last minute
            for key in [k for k, v in self.recent.items() if now - v[-1] > 60]:
                del self.recent[key]
        self.busy += 1
        return None

    def leave(self) -> None:
        self.busy = max(0, self.busy - 1)


# One search is 4 AI requests (plan + 3 recipes); "Try 3 other recipes" is 4 more.
ai_limiter = Limiter(per_minute=settings.ai_requests_per_minute, max_busy=settings.ai_max_busy)
photo_limiter = Limiter(per_minute=settings.photo_requests_per_minute)
