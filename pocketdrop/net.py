"""Network helpers: find this host's LAN IP and build connection URLs."""

import socket


def get_lan_ip():
    """Best-effort guess at the machine's LAN IP (the one other devices use)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # No packets are actually sent; this just picks a route.
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def base_url(host, port):
    scheme = "https" if port == 443 else "http"
    return f"{scheme}://{host}:{port}"
