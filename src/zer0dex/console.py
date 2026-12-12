"""Console output helpers shared by the CLI and the server."""
import sys

# Decorative markers paired with the ASCII text used when they cannot be written.
CHECK = ("✅", "[OK]")
CROSS = ("❌", "[FAIL]")
BULLET = ("•", "-")
DASH = ("—", "-")


def status_marker(marker, stream=None):
    """Return the marker symbol if ``stream`` can encode it, else its ASCII fallback.

    Streams with a legacy encoding, such as cp1252 when output is redirected on
    Windows, cannot represent symbols like a check mark. Only the marker is
    swapped; the rest of the message is printed unchanged.
    """
    symbol, fallback = marker
    if stream is None:
        stream = sys.stdout
    encoding = getattr(stream, "encoding", None)
    if not encoding:
        return symbol
    try:
        symbol.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return fallback
    return symbol
