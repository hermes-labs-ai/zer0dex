"""Exercise the Ollama body deadline with an ordinary streaming HTTP response."""
import json
import sys
import threading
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
        monkeypatch.setitem(sys.modules, "mem0", SimpleNamespace())
        monkeypatch.setitem(sys.modules, "chromadb", SimpleNamespace())
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with pytest.raises(SystemExit) as result:
                cli.cmd_check(SimpleNamespace())
            output = capsys.readouterr()
            assert result.value.code == 1
            assert f"{url} did not respond within 0.25 seconds" in output.out
            assert output.out.count("Model check skipped:") == 2
            assert "Traceback" not in output.err
            assert not sent_full_body.is_set()
        finally:
            stop_streaming.set()
            server.shutdown()
            thread.join()
    assert finished.wait(1)
