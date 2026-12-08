"""Regression tests for Ollama transport failures in zer0dex check."""
import http.client
import ssl
import sys
import urllib.error
import urllib.response
from io import BytesIO
from types import SimpleNamespace

import pytest

from zer0dex import cli


@pytest.mark.parametrize(("error", "during_read", "message"), [
    pytest.param(http.client.BadStatusLine("invalid status"), False, "invalid HTTP response", id="status"),
    pytest.param(http.client.LineTooLong("header line"), False, "invalid HTTP response", id="header"),
    pytest.param(http.client.LineTooLong("chunk size"), True, "invalid HTTP response", id="chunk"),
    pytest.param(OSError("read failed"), True, "Could not read", id="read-error"),
    pytest.param(ValueError("invalid URL"), False, "Could not read", id="url-error"),
    pytest.param(ssl.SSLError("TLS read failed"), True, "TLS failure", id="tls-read"),
    pytest.param(
        urllib.error.URLError(ssl.SSLCertVerificationError("certificate rejected")),
        False, "TLS failure", id="tls-handshake",
    ),
])
def test_check_reports_transport_failure(error, during_read, message, monkeypatch, capsys):
    url = "https://localhost:11434"

    class TagsResponse(BytesIO):
        def read(self, *args):
            raise error

    def open_tags(*args, **kwargs):
        if during_read:
            return TagsResponse()
        raise error

    monkeypatch.setattr(cli, "load_config", lambda: {"ollama_url": url})
    monkeypatch.setattr(cli.urllib.request, "urlopen", open_tags)
    for module in ("mem0", "chromadb", "ollama"):
        monkeypatch.setitem(sys.modules, module, SimpleNamespace())

    with pytest.raises(SystemExit) as result:
        cli.cmd_check(SimpleNamespace())

    assert result.value.code == 1
    output = capsys.readouterr()
    assert any(url in line and message in line for line in output.out.splitlines())
    assert output.out.count("Model check skipped:") == 2
    assert "ollama serve" not in output.out
    assert not output.err


def test_check_rejects_non_http_redirect_before_reading(monkeypatch, capsys):
    url = "http://localhost:11434"

    class RedirectedResponse(BytesIO):
        def read(self, *args):
            pytest.fail("check read a response from an unsupported transport")

    response = urllib.response.addinfourl(RedirectedResponse(), {}, "ftp://localhost/tags")
    monkeypatch.setattr(cli, "load_config", lambda: {"ollama_url": url})
    monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *args, **kwargs: response)
    for module in ("mem0", "chromadb", "ollama"):
        monkeypatch.setitem(sys.modules, module, SimpleNamespace())

    with pytest.raises(SystemExit) as result:
        cli.cmd_check(SimpleNamespace())

    assert result.value.code == 1
    assert response.closed
    output = capsys.readouterr()
    assert f"Endpoint at {url} returned an invalid HTTP response" in output.out
    assert output.out.count("Model check skipped:") == 2
    assert not output.err
