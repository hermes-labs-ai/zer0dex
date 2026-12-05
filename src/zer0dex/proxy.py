"""Keep the local Ollama client compatible with IPv6 loopback bypass lists."""

import os


def normalize_loopback_no_proxy():
    """Use the bare IPv6 loopback literal that HTTPX accepts in NO_PROXY."""
    for name in ("NO_PROXY", "no_proxy"):
        value = os.environ.get(name)
        if value is None:
            continue
        normalized = ",".join(
            entry.replace("[::1]", "::1") if entry.strip() == "[::1]" else entry
            for entry in value.split(",")
        )
        if normalized != value:
            os.environ[name] = normalized
