"""Exercise the Ollama body deadline with an ordinary streaming HTTP response."""
import json
import sys
import time
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from zer0dex import cli


def test_check_times_out_while_tags_response_keeps_arriving(monkeypatch, capsys):
    body = json.dumps({"models": [{"name": "mistral:7b"}, {"name": "nomic-embed-text"}]}).encode()
    stop_streaming = threading.Event()
    finished = threading.Event()
    sent_full_body = threading.Event()

    class TagsHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                for offset in range(0, len(body), 8):
                    if stop_streaming.wait(0.08):
                        return
                    self.wfile.write(body[offset:offset + 8])
                sent_full_body.set()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                finished.set()

        def log_message(self, format, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), TagsHandler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        monkeypatch.setattr(cli, "load_config", lambda: {"ollama_url": url})
        monkeypatch.setattr(cli, "OLLAMA_CHECK_TIMEOUT", 0.25, raising=False)
        urlopen = urllib.request.urlopen

        def open_with_long_socket_timeout(request_url, timeout):
            assert timeout in (0.25, 5)
            # Even a stalled socket cannot produce the expected diagnostic on time.
            return urlopen(request_url, timeout=5)

        monkeypatch.setattr(cli.urllib.request, "urlopen", open_with_long_socket_timeout)
        monkeypatch.setitem(sys.modules, "mem0", SimpleNamespace())
        monkeypatch.setitem(sys.modules, "chromadb", SimpleNamespace())
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            started = time.monotonic()
            with pytest.raises(SystemExit) as result:
                cli.cmd_check(SimpleNamespace())
            output = capsys.readouterr()
            assert result.value.code == 1
            assert f"{url} did not respond within 0.25 seconds" in output.out
            assert output.out.count("Model check skipped:") == 2
            assert "Traceback" not in output.err
            assert not sent_full_body.is_set()
            assert time.monotonic() - started < 5
        finally:
            stop_streaming.set()
            server.shutdown()
            thread.join()
    assert finished.wait(1)
