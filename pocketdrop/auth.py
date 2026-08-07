"""PIN authentication helpers (constant-time comparison)."""

import hmac


def check_pin(given, configured):
    """Return True if `given` matches the configured PIN."""
    if not configured:
        return False
    return hmac.compare_digest(str(given), str(configured))
