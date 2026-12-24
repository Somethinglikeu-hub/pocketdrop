"""PIN authentication helpers: comparison, default PIN and attempt limiting."""

import hmac
import secrets
import threading
import time


def check_pin(given, configured):
    """Return True if `given` matches the configured PIN."""
    if not configured:
        return False
    return hmac.compare_digest(
        str(given).encode("utf-8", "surrogatepass"),
        str(configured).encode("utf-8", "surrogatepass"),
    )


def generate_pin():
    """A random six-digit PIN, used when the owner did not choose one."""
    return f"{secrets.randbelow(1_000_000):06d}"


class AttemptLimiter:
    """Blocks an address for a while after too many wrong PINs in a row."""

    def __init__(self, max_failures=5, block_seconds=60, clock=time.monotonic):
        self.max_failures = max_failures
        self.block_seconds = block_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._failures = {}  # address -> (count, time of the last failure)

    def _drop_expired(self, now):
        expired = [
            address for address, (_count, last) in self._failures.items()
            if now - last >= self.block_seconds
        ]
        for address in expired:
            del self._failures[address]

    def retry_after(self, address):
        """Seconds this address still has to wait, 0 if it may try now."""
        with self._lock:
            now = self._clock()
            self._drop_expired(now)
            count, last = self._failures.get(address, (0, now))
            if count < self.max_failures:
                return 0
            return max(1, int(self.block_seconds - (now - last)))

    def record_failure(self, address):
        with self._lock:
            now = self._clock()
            self._drop_expired(now)
            count, _last = self._failures.get(address, (0, now))
            self._failures[address] = (count + 1, now)

    def reset(self, address):
        with self._lock:
            self._failures.pop(address, None)
