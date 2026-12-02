from app.core.rate_limit import SlidingWindowRateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_limiter_rejects_requests_above_the_limit_within_the_window():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=3, window_seconds=60, clock=clock)

    assert [limiter.allow("client") for _ in range(4)] == [True, True, True, False]
    assert limiter.allow("other-client") is True

    clock.now += 61
    assert limiter.allow("client") is True


def test_limiter_purges_expired_clients_so_memory_stays_bounded():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=10, window_seconds=60, clock=clock)

    for index in range(5000):
        limiter.allow(f"203.0.113.{index}")
    assert len(limiter) == 5000

    clock.now += 61
    limiter.allow("198.51.100.1")

    assert len(limiter) == 1


def test_limiter_keeps_clients_that_are_still_inside_the_window():
    clock = FakeClock()
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=60, clock=clock)

    limiter.allow("old")
    clock.now += 30
    limiter.allow("recent")
    limiter.allow("recent")
    clock.now += 31

    assert limiter.allow("recent") is False
    assert len(limiter) == 1
