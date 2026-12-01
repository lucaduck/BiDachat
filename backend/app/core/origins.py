"""Exact widget origins: scheme, host and port, nothing else (RS-10)."""

from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def normalize_origin(value: str) -> str:
    """Return `scheme://host[:port]` or raise ValueError for anything else."""
    origin = value.strip()
    try:
        parsed = urlsplit(origin)
        port = parsed.port
        hostname = parsed.hostname
    except ValueError as exc:
        raise ValueError("Invalid origin") from exc
    valid = (
        parsed.scheme in {"http", "https"}
        and hostname
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and "?" not in origin
        and "#" not in origin
        and not any(char.isspace() or char in "\\*%" for char in origin)
        and origin.isascii()
        and port != 0
    )
    if not valid:
        raise ValueError("Invalid origin")
    host = f"[{hostname}]" if ":" in hostname else hostname
    default_port = 443 if parsed.scheme == "https" else 80
    suffix = f":{port}" if port and port != default_port else ""
    return f"{parsed.scheme}://{host}{suffix}"


def is_local_origin(origin: str) -> bool:
    return urlsplit(origin).hostname in LOCAL_HOSTS
