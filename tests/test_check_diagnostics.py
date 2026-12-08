"""Tests for credential-safe Ollama diagnostics."""
import sys
import urllib.error
from io import BytesIO
from types import SimpleNamespace

import pytest

from zer0dex import cli


@pytest.mark.parametrize(("status", "message"), [(200, "Ollama is running"), (401, "returned HTTP 401")])
def test_check_omits_url_credentials_from_output(tmp_path, monkeypatch, capsys, status, message):
    monkeypatch.chdir(tmp_path)
    url = "https://fake-user:fake-password@[::1]:11434/proxy?api_key=fake-token#fake-fragment"
    cli.save_config({"ollama_url": url})
    monkeypatch.setitem(sys.modules, "mem0", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "chromadb", SimpleNamespace())
    monkeypatch.setattr(cli, "require_ollama_client", lambda: True)

    def tags(request_url, timeout):
        assert request_url == f"{url}/api/tags"
        if status != 200:
            raise urllib.error.HTTPError(request_url, status, "Unauthorized", {}, None)
        return BytesIO(b'{"models": [{"name": "mistral:7b"}, {"name": "nomic-embed-text"}]}')

    monkeypatch.setattr(cli.urllib.request, "urlopen", tags)
    if status == 200:
        cli.cmd_check(SimpleNamespace())
    else:
        with pytest.raises(SystemExit) as result:
            cli.cmd_check(SimpleNamespace())
        assert result.value.code == 1

    output = capsys.readouterr()
    diagnostic = next(line for line in output.out.splitlines() if message in line)
    assert "https://[::1]:11434" in diagnostic
    for private_part in ("fake-user", "fake-password", "api_key", "fake-token", "fake-fragment", "/proxy"):
        assert private_part not in output.out + output.err


@pytest.mark.parametrize("url", [42, None, "file:///tmp/ollama", "http://localhost:bad-port"])
def test_check_rejects_invalid_ollama_url_before_opening(url, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cli.save_config({"ollama_url": url})
    for module in ("mem0", "chromadb", "ollama"):
        monkeypatch.setitem(sys.modules, module, SimpleNamespace())

    def unexpected_request(*args, **kwargs):
        pytest.fail("invalid Ollama URL reached urlopen")

    monkeypatch.setattr(cli.urllib.request, "urlopen", unexpected_request)
    with pytest.raises(SystemExit) as result:
        cli.cmd_check(SimpleNamespace())

    assert result.value.code == 1
    output = capsys.readouterr()
    assert "Invalid Ollama URL" in output.out
    assert output.out.count("Model check skipped:") == 2
    assert not output.err
