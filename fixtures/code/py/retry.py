"""Retry helper."""
MAX_ATTEMPTS = 4


def backoff(attempt, base=0.25):
    """Exponential backoff with a hard ceiling of eight seconds."""
    return min(8.0, base * (2 ** attempt))


def run_with_retry(fn, attempts=MAX_ATTEMPTS):
    """Call fn until it stops raising, or give up after MAX_ATTEMPTS."""
    last = None
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # the caller decides what is fatal
            last = exc
    raise last
