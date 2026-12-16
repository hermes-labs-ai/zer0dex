"""Tests for zer0dex CLI — config, parsing, and check command."""
import argparse
import io
import json
import os
import stat
import subprocess
import sys
import threading
import urllib.error
from io import BytesIO
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from zer0dex import cli
from zer0dex import server as server_mod
from zer0dex.console import BULLET, CHECK, CROSS, DASH, status_marker
from zer0dex.cli import load_config, port_number, positive_int, save_config
from zer0dex.proxy import normalize_loopback_no_proxy
from zer0dex.server import Mem0Handler


@pytest.fixture
def tmp_workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def clean_no_proxy(monkeypatch):
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("variable", ["NO_PROXY", "no_proxy"])
def test_normalize_loopback_no_proxy_preserves_other_entries(variable, clean_no_proxy, monkeypatch):
    original = "localhost, [::1] ,example.invalid,,::1,[::1]:3000,[2001:db8::1]"
    monkeypatch.setenv(variable, original)
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    normalize_loopback_no_proxy()
    assert os.environ[variable] == original.replace(" [::1] ", " ::1 ")
    assert os.environ["HTTP_PROXY"] == "http://127.0.0.1:9"


@pytest.mark.parametrize("command", ["seed", "serve"])
def test_cli_normalizes_loopback_before_startup(command, clean_no_proxy, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "localhost,[::1]")

    def startup(_args):
        assert os.environ["NO_PROXY"] == "localhost,::1"

    monkeypatch.setattr(cli, f"cmd_{command}", startup)
    options = ["--source", "notes.md"] if command == "seed" else []
    monkeypatch.setattr(sys, "argv", ["zer0dex", command, *options])
    cli.main()


class TestConfig:
    def test_load_config_missing_file(self, tmp_workdir):
        assert load_config() == {}

    def test_save_and_load_roundtrip(self, tmp_workdir):
        cfg = {"collection": "test", "port": 9999}
        save_config(cfg)
        loaded = load_config()
        assert loaded == cfg

    def test_save_creates_json_file(self, tmp_workdir):
        save_config({"key": "val"})
        raw = (tmp_workdir / ".zer0dex.json").read_text()
        assert json.loads(raw) == {"key": "val"}


class TestCLIParsing:
    @pytest.mark.parametrize("script_name", ["cli.py", "seed.py", "server.py"])
    def test_raw_script_help_without_install(self, script_name, tmp_path):
        script = Path(cli.__file__).with_name(script_name)
        result = subprocess.run(
            [sys.executable, "-E", "-S", str(script), "--help"],
            cwd=tmp_path, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        assert "usage:" in result.stdout

    def test_help_exits_zero(self):
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "--help"],
            capture_output=True, text=True,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert result.returncode == 0
        assert "zer0dex" in result.stdout

    def test_no_command_exits_nonzero(self):
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli"],
            capture_output=True, text=True,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert result.returncode == 1

    def test_check_subcommand_in_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "--help"],
            capture_output=True, text=True,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert "check" in result.stdout

    def test_all_commands_in_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "--help"],
            capture_output=True, text=True,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        for cmd in ["check", "init", "seed", "serve", "stop", "query", "status", "add"]:
            assert cmd in result.stdout, f"Missing command: {cmd}"

    def test_version_flag_exits_zero_and_matches_package_metadata(self):
        from importlib.metadata import PackageNotFoundError
        from importlib.metadata import version as pkg_version

        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "--version"],
            capture_output=True, text=True,
            cwd=str(Path(__file__).resolve().parent.parent),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert result.returncode == 0
        try:
            expected = pkg_version("zer0dex")
        except PackageNotFoundError:
            expected = "unknown"
        assert result.stdout.strip() == f"zer0dex {expected}"


class TestInit:
    def test_init_creates_config_and_dir(self, tmp_workdir):
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "init"],
            capture_output=True, text=True,
            cwd=str(tmp_workdir),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert result.returncode == 0
        assert (tmp_workdir / ".zer0dex.json").exists()
        assert (tmp_workdir / ".zer0dex").is_dir()

    def test_init_config_has_required_keys(self, tmp_workdir):
        subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "init"],
            capture_output=True, text=True,
            cwd=str(tmp_workdir),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        cfg = json.loads((tmp_workdir / ".zer0dex.json").read_text())
        for key in ["collection", "chroma_path", "port", "user_id", "llm_model", "embed_model", "ollama_url"]:
            assert key in cfg, f"Missing config key: {key}"

    def test_init_custom_collection(self, tmp_workdir):
        subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "init", "--collection", "mytest"],
            capture_output=True, text=True,
            cwd=str(tmp_workdir),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        cfg = json.loads((tmp_workdir / ".zer0dex.json").read_text())
        assert cfg["collection"] == "mytest"


class TestCheck:
    @pytest.mark.parametrize(("response", "message"), [
        (TimeoutError("timed out"), "did not respond within"),
        (urllib.error.URLError(ConnectionRefusedError()), "not reachable"),
        (urllib.error.URLError(TimeoutError("timed out")), "did not respond within"),
        (IncompleteRead(b"partial"), "returned an incomplete response"),
        (ConnectionResetError("reset by peer"), "Connection interrupted"),
        (urllib.error.HTTPError("/api/tags", 503, "Unavailable", {}, None), "returned HTTP 503"),
        (b"<html>", "did not return Ollama JSON"),
        (b"null", "did not return Ollama model data"),
        (b'{"models": null}', "did not return Ollama model data"),
        (b'{"models": [1]}', "did not return Ollama model data"),
        (b'{"models": [{"name": null}]}', "did not return Ollama model data"),
    ])
    def test_unusable_tags_response(self, tmp_workdir, monkeypatch, capsys, response, message):
        url = "http://localhost:18999"
        save_config({"ollama_url": url})

        class TagsResponse(BytesIO):
            def read(self, *args):
                if isinstance(response, (IncompleteRead, ConnectionError)):
                    raise response
                return super().read(*args)

        def tags(*args, **kwargs):
            if isinstance(response, Exception) and not isinstance(response, (IncompleteRead, ConnectionError)):
                raise response
            return TagsResponse(response if isinstance(response, bytes) else b"")

        monkeypatch.setattr(cli.urllib.request, "urlopen", tags)
        with pytest.raises(SystemExit) as result:
            cli.cmd_check(SimpleNamespace())
        assert result.value.code == 1
        output = capsys.readouterr().out
        assert any(url in line and message in line for line in output.splitlines())
        assert output.count("Model check skipped:") == 2

    def test_check_fails_with_invalid_ollama_port(self, tmp_workdir):
        """Reject an invalid port through the CLI entry point."""
        save_config({"ollama_url": "http://localhost:99999"})
        result = subprocess.run(
            [sys.executable, "-m", "zer0dex.cli", "check"],
            capture_output=True, text=True,
            cwd=str(tmp_workdir),
            env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")},
        )
        assert result.returncode == 1
        assert "Invalid Ollama URL" in result.stdout
        assert "Traceback" not in result.stderr

    def test_check_requires_python_ollama_client(self, tmp_workdir, monkeypatch, capsys):
        """The mem0 Ollama providers need this extra client at first use."""
        response = BytesIO(b'{"models": [{"name": "mistral:7b"}, {"name": "nomic-embed-text"}]}')
        monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *args, **kwargs: response)
        monkeypatch.setitem(sys.modules, "ollama", None)

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_check(SimpleNamespace())

        assert exit_info.value.code == 1
        assert "Python package 'ollama' is not installed" in capsys.readouterr().out

    def test_check_keeps_ipv6_bypass_for_tags_lookup(self, tmp_workdir, clean_no_proxy, monkeypatch):
        save_config({"ollama_url": "http://[::1]:11434"})
        monkeypatch.setenv("NO_PROXY", "[::1]")

        def read_tags(url, timeout):
            assert url == "http://[::1]:11434/api/tags"
            assert cli.urllib.request.proxy_bypass_environment("[::1]:11434")
            return BytesIO(b'{"models": [{"name": "mistral:7b"}, {"name": "nomic-embed-text"}]}')

        def import_ollama():
            assert os.environ["NO_PROXY"] == "::1"
            return True

        monkeypatch.setattr(cli.urllib.request, "urlopen", read_tags)
        monkeypatch.setitem(sys.modules, "mem0", SimpleNamespace())
        monkeypatch.setitem(sys.modules, "chromadb", SimpleNamespace())
        monkeypatch.setattr(cli, "require_ollama_client", import_ollama)
        cli.cmd_check(SimpleNamespace())


class TestRuntimePrerequisites:
    def test_query_limit_must_be_positive(self):
        with pytest.raises(argparse.ArgumentTypeError, match="positive integer"):
            positive_int("0")

        assert positive_int("3") == 3

    def test_port_number_accepts_only_valid_tcp_ports(self):
        for bad in ["0", "-1", "65536"]:
            with pytest.raises(argparse.ArgumentTypeError, match="between 1 and 65535"):
                port_number(bad)

        with pytest.raises(argparse.ArgumentTypeError, match="integer"):
            port_number("abc")

        assert port_number("1") == 1
        assert port_number("65535") == 65535

    def test_standalone_seed_handles_missing_dependency_without_install(self, tmp_path):
        source = tmp_path / "memory.md"
        source.write_text("# Memory\nA fixture for standalone startup.\n")
        script = Path(cli.__file__).with_name("seed.py")
        result = subprocess.run(
            [sys.executable, "-E", "-S", str(script), "--source", str(source)],
            cwd=tmp_path, capture_output=True, text=True,
        )
        assert result.returncode == 1
        assert "Python package 'ollama' is not installed" in result.stderr
        assert "Traceback" not in result.stderr

    def test_seed_dry_run_does_not_need_runtime_clients(self, tmp_workdir, monkeypatch, capsys):
        source = tmp_workdir / "memory.md"
        source.write_text("# Memory\nA fixture for dry-run output.\n")
        monkeypatch.setitem(sys.modules, "ollama", None)
        monkeypatch.setitem(sys.modules, "mem0", None)

        cli.cmd_seed(SimpleNamespace(source=[str(source)], dry_run=True))

        assert "Would seed 1 chunks" in capsys.readouterr().out

    def test_seed_fails_clearly_without_python_ollama_client(self, tmp_workdir, monkeypatch, capsys):
        source = tmp_workdir / "memory.md"
        source.write_text("# Memory\nA fixture for prerequisite output.\n")
        monkeypatch.setitem(sys.modules, "ollama", None)

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_seed(SimpleNamespace(source=[str(source)], dry_run=False))

        assert exit_info.value.code == 1
        assert "Python package 'ollama' is not installed" in capsys.readouterr().out

    def test_foreground_serve_propagates_server_failure(self, monkeypatch):
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=7))

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_serve(SimpleNamespace(port=None, background=False))

        assert exit_info.value.code == 7

    def test_background_serve_waits_for_readiness(self, tmp_workdir, monkeypatch, capsys):
        process = SimpleNamespace(pid=123, poll=lambda: None)
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli, "port_is_in_use", lambda port: False)
        monkeypatch.setattr(cli.subprocess, "Popen", lambda *args, **kwargs: process)
        monkeypatch.setattr(cli, "wait_for_server", lambda port, process, token: True)

        cli.cmd_serve(SimpleNamespace(port=None, background=True))

        assert "server started (PID 123, port 18420)" in capsys.readouterr().out
        state = json.loads((tmp_workdir / ".zer0dex" / "server.json").read_text())
        assert state["pid"] == 123
        assert state["port"] == 18420
        assert state["token"]

    def test_background_serve_fails_when_not_ready(self, tmp_workdir, monkeypatch):
        calls = []
        process = SimpleNamespace(
            pid=123,
            poll=lambda: None,
            terminate=lambda: calls.append("terminate"),
            wait=lambda timeout=None: calls.append(("wait", timeout)),
        )
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli, "port_is_in_use", lambda port: False)
        monkeypatch.setattr(cli.subprocess, "Popen", lambda *args, **kwargs: process)
        monkeypatch.setattr(cli, "wait_for_server", lambda port, process, token: False)

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_serve(SimpleNamespace(port=None, background=True))

        assert exit_info.value.code == 1
        assert calls == ["terminate", ("wait", 5)]
        assert not cli.server_state_file().exists()

    def test_stop_terminates_verified_background_server(self, tmp_workdir, monkeypatch, capsys):
        cli.save_server_state(123, "launch-token", 18420)
        checks = iter([True, False, False])
        signal_calls = []
        monkeypatch.setattr(cli, "process_is_running", lambda pid: next(checks))
        monkeypatch.setattr(cli, "is_managed_server_process", lambda state: True)
        monkeypatch.setattr(cli.os, "kill", lambda pid, sig: signal_calls.append((pid, sig)))

        cli.cmd_stop(SimpleNamespace())

        assert signal_calls == [(123, cli.signal.SIGTERM)]
        assert not (tmp_workdir / ".zer0dex" / "server.json").exists()
        assert "server stopped (PID 123)" in capsys.readouterr().out

    def test_stop_cleans_dead_server_state(self, tmp_workdir, monkeypatch, capsys):
        cli.save_server_state(123, "launch-token", 18420)
        monkeypatch.setattr(cli, "process_is_running", lambda pid: False)

        cli.cmd_stop(SimpleNamespace())

        assert not (tmp_workdir / ".zer0dex" / "server.json").exists()
        assert "Removed stale" in capsys.readouterr().out

    def test_stop_refuses_reused_or_unrelated_pid(self, tmp_workdir, monkeypatch, capsys):
        cli.save_server_state(123, "launch-token", 18420)
        signal_calls = []
        monkeypatch.setattr(cli, "process_is_running", lambda pid: True)
        monkeypatch.setattr(cli, "is_managed_server_process", lambda state: False)
        monkeypatch.setattr(cli.os, "kill", lambda pid, sig: signal_calls.append((pid, sig)))

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_stop(SimpleNamespace())

        assert exit_info.value.code == 1
        assert signal_calls == []
        assert (tmp_workdir / ".zer0dex" / "server.json").exists()
        assert "refusing to signal the recorded PID" in capsys.readouterr().out

    def test_managed_process_identity_requires_server_and_launch_token(self, monkeypatch):
        state = {"pid": 123, "token": "launch-token", "port": 18420}
        monkeypatch.setattr(cli, "managed_server_pid", lambda port, token: 123)
        assert cli.is_managed_server_process(state)

        monkeypatch.setattr(cli, "managed_server_pid", lambda port, token: 456)
        assert not cli.is_managed_server_process(state)

    def test_server_state_uses_configured_storage_path(self, tmp_workdir):
        config = {"chroma_path": "custom-memory"}

        cli.save_server_state(123, "launch-token", 18420, config)

        state_file = tmp_workdir / "custom-memory" / "server.json"
        expected = {"pid": 123, "token": "launch-token", "port": 18420}
        assert json.loads(state_file.read_text(encoding="utf-8")) == expected
        assert cli.load_server_state(config) == expected
        # Windows mode bits cannot describe the file's access control list.
        if os.name == "posix":
            assert stat.S_IMODE(state_file.stat().st_mode) == 0o600
        assert not (tmp_workdir / ".zer0dex" / "server.json").exists()

    def test_invalid_server_port_is_stale_state(self, tmp_workdir):
        state_file = tmp_workdir / ".zer0dex" / "server.json"
        state_file.parent.mkdir()
        state_file.write_text(
            json.dumps({"pid": 123, "token": "launch-token", "port": 70000})
        )

        assert cli.load_server_state() is None

    def test_boolean_pid_is_stale_state(self, tmp_workdir):
        state_file = tmp_workdir / ".zer0dex" / "server.json"
        state_file.parent.mkdir()
        state_file.write_text(
            json.dumps({"pid": True, "token": "launch-token", "port": 18420})
        )

        assert cli.load_server_state() is None

    def test_stop_is_a_successful_noop_when_repeated(self, tmp_workdir, capsys):
        cli.cmd_stop(SimpleNamespace())

        assert "No managed zer0dex background server is running" in capsys.readouterr().out

    def test_background_serve_rejects_an_occupied_port(self, monkeypatch, capsys):
        monkeypatch.setattr(cli, "require_ollama_client", lambda: True)
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli, "port_is_in_use", lambda port: True)

        with pytest.raises(SystemExit) as exit_info:
            cli.cmd_serve(SimpleNamespace(port=18420, background=True))

        assert exit_info.value.code == 1
        assert "port 18420 is already in use" in capsys.readouterr().out

    def test_background_readiness_wait_observes_health_endpoint(self):
        class HealthHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                body = b'{"status": "ok", "count": 0}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = HTTPServer(("127.0.0.1", 0), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        process = SimpleNamespace(poll=lambda: None)
        try:
            assert cli.wait_for_server(server.server_port, process, timeout_seconds=1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


class TestCliLocalServerExchange:
    def test_status_query_and_add_against_local_handler(self, capsys):
        """Exercise the CLI HTTP calls without requiring an Ollama runtime."""
        class FakeMemory:
            def __init__(self):
                self.memories = ["Use concise factual replies."]

            def get_all(self, *, filters, top_k):
                assert filters == {"user_id": "agent"}
                return {
                    "results": [
                        {"memory": text} for text in self.memories[:top_k]
                    ]
                }

            def search(self, text, *, filters, top_k):
                assert filters == {"user_id": "agent"}
                return {
                    "results": [
                        {"memory": memory, "score": 0.91}
                        for memory in self.memories[:top_k]
                    ]
                }

            def add(self, text, *, user_id):
                assert user_id == "agent"
                self.memories.append(text)
                return {"results": [{"memory": text}]}

        original_memory = Mem0Handler.memory
        original_user_id = Mem0Handler.user_id
        original_min_score = Mem0Handler.min_score
        Mem0Handler.memory = FakeMemory()
        Mem0Handler.user_id = "agent"
        Mem0Handler.min_score = 0.3
        server = HTTPServer(("127.0.0.1", 0), Mem0Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_port

        try:
            cli.cmd_status(SimpleNamespace(port=port))
            cli.cmd_query(SimpleNamespace(text="reply style", limit=5, port=port))
            cli.cmd_add(SimpleNamespace(text="The service is loopback-only.", port=port))
            cli.cmd_status(SimpleNamespace(port=port))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
            Mem0Handler.memory = original_memory
            Mem0Handler.user_id = original_user_id
            Mem0Handler.min_score = original_min_score

        output = capsys.readouterr().out
        assert "Memories: 1" in output
        assert "[0.910] Use concise factual replies." in output
        assert "Added 1 memory(ies)" in output
        assert "Memories: 2" in output

    def test_add_with_zero_extracted_memories_exits_nonzero(self, capsys):
        """Regression test: `zer0dex add` must not report success when the
        extraction model stores nothing (e.g. duplicate/uninformative text).
        Before the fix this printed 'Added 0 memory(ies)' and exited 0."""

        class NoOpMemory:
            def add(self, text, *, user_id):
                assert user_id == "agent"
                return {"results": []}

        original_memory = Mem0Handler.memory
        original_user_id = Mem0Handler.user_id
        Mem0Handler.memory = NoOpMemory()
        Mem0Handler.user_id = "agent"
        server = HTTPServer(("127.0.0.1", 0), Mem0Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_port

        try:
            with pytest.raises(SystemExit) as exit_info:
                cli.cmd_add(SimpleNamespace(text="already known fact", port=port))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
            Mem0Handler.memory = original_memory
            Mem0Handler.user_id = original_user_id

        assert exit_info.value.code != 0
        output = capsys.readouterr().out
        assert "Added 0 memory" not in output
        assert "Error" in output

    @pytest.mark.parametrize(
        ("command", "args", "timeout"),
        [
            ("status", SimpleNamespace(port=18420), 3),
            ("query", SimpleNamespace(text="query", limit=5, port=18420), 5),
            ("add", SimpleNamespace(text="new fact", port=18420), 30),
        ],
    )
    @pytest.mark.parametrize(
        "timeout_error",
        [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))],
    )
    def test_commands_report_server_timeouts(
        self, monkeypatch, capsys, command, args, timeout, timeout_error
    ):
        monkeypatch.setattr(cli, "load_config", lambda: {})

        def timeout_request(*request_args, **request_kwargs):
            assert request_kwargs["timeout"] == timeout
            raise timeout_error

        monkeypatch.setattr(cli.urllib.request, "urlopen", timeout_request)
        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        captured = capsys.readouterr()
        output = captured.out
        assert "timed out" in output or "did not respond" in output
        assert f"port {args.port}" in output
        assert sum(line.startswith("Error:") for line in output.splitlines()) == 1
        assert "Traceback" not in captured.err
        if command == "add":
            assert "request may already have succeeded" in output
            assert "does not establish that retrying is safe" in output

    @pytest.mark.parametrize(
        ("command", "args", "timeout"),
        [
            ("status", SimpleNamespace(port=None), 3),
            ("query", SimpleNamespace(text="query", limit=5, port=None), 5),
            ("add", SimpleNamespace(text="new fact", port=None), 30),
        ],
    )
    def test_commands_handle_a_server_that_accepts_but_does_not_respond(
        self, monkeypatch, capsys, command, args, timeout
    ):
        class StalledHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def _stall(self):
                self.server.request_received.set()
                self.server.release_request.wait()

            do_GET = _stall
            do_POST = _stall

        server = HTTPServer(("127.0.0.1", 0), StalledHandler)
        server.request_received = threading.Event()
        server.release_request = threading.Event()
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        args.port = server.server_port
        monkeypatch.setattr(cli, "load_config", lambda: {})
        original_urlopen = cli.urllib.request.urlopen

        def shorten_test_timeout(request, timeout):
            assert timeout == timeout_value
            return original_urlopen(request, timeout=0.05)

        timeout_value = timeout
        monkeypatch.setattr(cli.urllib.request, "urlopen", shorten_test_timeout)

        try:
            with pytest.raises(SystemExit) as exit_info:
                getattr(cli, f"cmd_{command}")(args)
            assert exit_info.value.code == 1
            assert server.request_received.wait(timeout=1)
        finally:
            server.release_request.set()
            server.shutdown()
            server.server_close()
            thread.join()

        output = capsys.readouterr().out
        assert "did not respond" in output or "timed out" in output
        if command == "add":
            assert "request may already have succeeded" in output
            assert "does not establish that retrying is safe" in output

    @pytest.mark.parametrize(
        ("command", "args"),
        [
            ("status", SimpleNamespace(port=18420)),
            ("query", SimpleNamespace(text="query", limit=5, port=18420)),
            ("add", SimpleNamespace(text="new fact", port=18420)),
        ],
    )
    def test_commands_report_non_json_responses(self, monkeypatch, capsys, command, args):
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *a, **kw: BytesIO(b"<html>"))

        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        assert "invalid JSON response" in capsys.readouterr().out

    @pytest.mark.parametrize(
        ("command", "args"),
        [
            ("status", SimpleNamespace(port=18420)),
            ("query", SimpleNamespace(text="query", limit=5, port=18420)),
            ("add", SimpleNamespace(text="new fact", port=18420)),
        ],
    )
    def test_commands_report_invalid_utf8_responses(self, monkeypatch, capsys, command, args):
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *a, **kw: BytesIO(b"\xff"))

        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        captured = capsys.readouterr()
        assert "invalid JSON response" in captured.out
        assert "Traceback" not in captured.err

    @pytest.mark.parametrize(
        ("command", "args"),
        [
            ("status", SimpleNamespace(port=18420)),
            ("query", SimpleNamespace(text="query", limit=5, port=18420)),
            ("add", SimpleNamespace(text="new fact", port=18420)),
        ],
    )
    @pytest.mark.parametrize("response", [b"null", b"[]"])
    def test_commands_reject_unexpected_json_structures(
        self, monkeypatch, capsys, command, args, response
    ):
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *a, **kw: BytesIO(response))

        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        captured = capsys.readouterr()
        assert "unexpected JSON response" in captured.out
        assert "Traceback" not in captured.err

    @pytest.mark.parametrize(
        ("command", "args", "response"),
        [
            ("status", SimpleNamespace(port=18420), {"status": "ok"}),
            ("status", SimpleNamespace(port=18420), {"status": None, "count": 0}),
            ("status", SimpleNamespace(port=18420), {"status": "ok", "count": None}),
            ("status", SimpleNamespace(port=18420), {"status": "ok", "count": "0"}),
            ("status", SimpleNamespace(port=18420), {"status": "ok", "count": True}),
            ("status", SimpleNamespace(port=18420), {"status": "ok", "count": -1}),
            ("query", SimpleNamespace(text="query", limit=5, port=18420), {}),
            ("query", SimpleNamespace(text="query", limit=5, port=18420), {"memories": None}),
            (
                "query",
                SimpleNamespace(text="query", limit=5, port=18420),
                {"memories": [{"text": "memory"}]},
            ),
            (
                "query",
                SimpleNamespace(text="query", limit=5, port=18420),
                {"memories": [{"text": "memory", "score": "not-a-number"}]},
            ),
            (
                "query",
                SimpleNamespace(text="query", limit=5, port=18420),
                {"memories": [{"text": "memory", "score": None}]},
            ),
            (
                "query",
                SimpleNamespace(text="query", limit=5, port=18420),
                {"memories": [{"text": "memory", "score": True}]},
            ),
            (
                "query",
                SimpleNamespace(text="query", limit=5, port=18420),
                {"memories": [{"text": None, "score": 0.5}]},
            ),
            ("add", SimpleNamespace(text="new fact", port=18420), {}),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": 1},
            ),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": None, "memories": []},
            ),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": 0, "memories": None},
            ),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": True, "memories": ["new fact"]},
            ),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": 1, "memories": [None]},
            ),
            (
                "add",
                SimpleNamespace(text="new fact", port=18420),
                {"count": 2, "memories": ["new fact"]},
            ),
        ],
    )
    def test_commands_reject_missing_or_malformed_response_fields(
        self, monkeypatch, capsys, command, args, response
    ):
        monkeypatch.setattr(cli, "load_config", lambda: {})
        body = json.dumps(response).encode()
        monkeypatch.setattr(
            cli.urllib.request, "urlopen", lambda *a, **kw: BytesIO(body)
        )

        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        captured = capsys.readouterr()
        assert "unexpected JSON response" in captured.out
        assert "Traceback" not in captured.err

    def test_query_preserves_valid_empty_result(self, monkeypatch, capsys):
        monkeypatch.setattr(cli, "load_config", lambda: {})
        monkeypatch.setattr(
            cli.urllib.request,
            "urlopen",
            lambda *a, **kw: BytesIO(b'{"memories": []}'),
        )

        cli.cmd_query(SimpleNamespace(text="query", limit=5, port=18420))

        assert capsys.readouterr().out.strip() == "No relevant memories found."

    @pytest.mark.parametrize(
        ("command", "args"),
        [
            ("status", SimpleNamespace(port=18420)),
            ("query", SimpleNamespace(text="query", limit=5, port=18420)),
            ("add", SimpleNamespace(text="new fact", port=18420)),
        ],
    )
    @pytest.mark.parametrize(
        "read_error",
        [IncompleteRead(b"partial"), ConnectionResetError("reset by peer")],
    )
    def test_commands_handle_incomplete_response_reads(
        self, monkeypatch, capsys, command, args, read_error
    ):
        monkeypatch.setattr(cli, "load_config", lambda: {})

        class FailingResponse:
            def read(self):
                raise read_error

        monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *a, **kw: FailingResponse())

        with pytest.raises(SystemExit) as exit_info:
            getattr(cli, f"cmd_{command}")(args)

        assert exit_info.value.code == 1
        captured = capsys.readouterr()
        assert "could not read a complete response" in captured.out
        assert "Traceback" not in captured.err


SRC_DIR = str(Path(__file__).resolve().parent.parent / "src")
ALL_MARKERS = [CHECK, CROSS, BULLET, DASH]


def strict_stream(encoding):
    """A text stream that raises on any character its encoding cannot represent."""
    return io.TextIOWrapper(io.BytesIO(), encoding=encoding, errors="strict")


def run_init_with_stdout_encoding(workdir, encoding):
    env = {**os.environ, "PYTHONPATH": SRC_DIR, "PYTHONIOENCODING": f"{encoding}:strict"}
    env.pop("PYTHONUTF8", None)
    return subprocess.run(
        [sys.executable, "-m", "zer0dex.cli", "init"],
        capture_output=True,
        cwd=str(workdir),
        env=env,
    )


class TestStatusMarkers:
    @pytest.mark.parametrize("marker", ALL_MARKERS)
    def test_utf8_stream_keeps_symbol(self, marker):
        assert status_marker(marker, strict_stream("utf-8")) == marker[0]

    @pytest.mark.parametrize("marker", ALL_MARKERS)
    def test_ascii_stream_gets_fallback(self, marker):
        stream = strict_stream("ascii")
        fallback = status_marker(marker, stream)
        assert fallback == marker[1]
        stream.write(fallback)
        stream.flush()

    @pytest.mark.parametrize("marker", ALL_MARKERS)
    def test_cp1252_stream_never_raises(self, marker):
        stream = strict_stream("cp1252")
        stream.write(status_marker(marker, stream))
        stream.flush()

    def test_cp1252_replaces_check_and_cross(self):
        stream = strict_stream("cp1252")
        assert status_marker(CHECK, stream) == "[OK]"
        assert status_marker(CROSS, stream) == "[FAIL]"

    def test_defaults_to_current_stdout(self, monkeypatch):
        monkeypatch.setattr(sys, "stdout", strict_stream("cp1252"))
        assert status_marker(CHECK) == "[OK]"
        monkeypatch.setattr(sys, "stdout", strict_stream("utf-8"))
        assert status_marker(CHECK) == CHECK[0]

    def test_init_succeeds_on_strict_cp1252_stdout(self, tmp_workdir):
        result = run_init_with_stdout_encoding(tmp_workdir, "cp1252")
        assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
        assert b"Traceback" not in result.stderr
        assert result.stdout.decode("cp1252").startswith("[OK] zer0dex initialized")
        cfg = json.loads((tmp_workdir / ".zer0dex.json").read_text())
        assert cfg["chroma_path"] == ".zer0dex"
        assert (tmp_workdir / ".zer0dex").is_dir()

    def test_init_keeps_symbol_on_utf8_stdout(self, tmp_workdir):
        result = run_init_with_stdout_encoding(tmp_workdir, "utf-8")
        assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
        assert result.stdout.decode("utf-8").startswith("\u2705 zer0dex initialized")
        assert (tmp_workdir / ".zer0dex.json").exists()
        assert (tmp_workdir / ".zer0dex").is_dir()


class TestServerReadyBanner:
    @pytest.fixture
    def fake_runtime(self, monkeypatch, clean_no_proxy):
        """Run server.main() without mem0, Ollama or a real socket."""
        fake_memory = object()
        fake_mem0 = SimpleNamespace(
            Memory=SimpleNamespace(from_config=lambda config: fake_memory)
        )
        monkeypatch.setitem(sys.modules, "mem0", fake_mem0)
        monkeypatch.setitem(sys.modules, "ollama", SimpleNamespace())
        monkeypatch.setattr(
            server_mod, "get_all_for_user", lambda memory, user_id: {"results": [1, 2]}
        )

        class FakeHTTPServer:
            def __init__(self, address, handler):
                pass

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                pass

        monkeypatch.setattr(server_mod, "HTTPServer", FakeHTTPServer)
        monkeypatch.setattr(sys, "argv", ["zer0dex-server", "--port", "18420"])
        for name in ("memory", "user_id", "min_score", "instance_token"):
            monkeypatch.setattr(Mem0Handler, name, getattr(Mem0Handler, name, None))

    @pytest.mark.parametrize(
        ("encoding", "banner"),
        [
            ("ascii", "Ready - 2 memories, serving on port 18420"),
            ("utf-8", "Ready \u2014 2 memories, serving on port 18420"),
        ],
    )
    def test_ready_banner(self, fake_runtime, monkeypatch, encoding, banner):
        stream = strict_stream(encoding)
        monkeypatch.setattr(sys, "stdout", stream)
        assert server_mod.main() == 0
        stream.flush()
        assert banner in stream.buffer.getvalue().decode(encoding)


# Extra arguments each subcommand needs besides --port.
PORT_COMMANDS = {
    "init": [],
    "seed": ["--source", "notes.md"],
    "serve": [],
    "query": ["some text"],
    "status": [],
    "add": ["some text"],
}


class TestPortFlags:
    @pytest.mark.parametrize("command", sorted(PORT_COMMANDS))
    @pytest.mark.parametrize("port", ["-1", "0", "65536", "abc"])
    def test_invalid_port_is_rejected_before_dispatch(self, command, port, monkeypatch, capsys):
        def dispatched(_args):
            pytest.fail(f"cmd_{command} must not run for --port {port}")

        monkeypatch.setattr(cli, f"cmd_{command}", dispatched)
        monkeypatch.setattr(sys, "argv", ["zer0dex", command, *PORT_COMMANDS[command], f"--port={port}"])

        with pytest.raises(SystemExit) as exit_info:
            cli.main()

        assert exit_info.value.code == 2
        error = capsys.readouterr().err
        assert "argument --port" in error
        assert "between 1 and 65535" in error
        assert "Traceback" not in error

    @pytest.mark.parametrize("command", sorted(PORT_COMMANDS))
    @pytest.mark.parametrize("port", [1, 65535])
    def test_boundary_ports_are_accepted(self, command, port, monkeypatch):
        received = []
        monkeypatch.setattr(cli, f"cmd_{command}", received.append)
        monkeypatch.setattr(sys, "argv", ["zer0dex", command, *PORT_COMMANDS[command], f"--port={port}"])

        cli.main()

        assert received[0].port == port

    def test_init_without_port_keeps_default(self, tmp_workdir, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["zer0dex", "init"])

        cli.main()

        assert load_config()["port"] == 18420

    @pytest.mark.parametrize("port", ["-1", "0", "65536", "abc"])
    def test_invalid_init_port_writes_nothing(self, tmp_workdir, monkeypatch, port):
        monkeypatch.setattr(sys, "argv", ["zer0dex", "init", f"--port={port}"])

        with pytest.raises(SystemExit):
            cli.main()

        assert list(tmp_workdir.iterdir()) == []

    def test_invalid_init_port_keeps_existing_config(self, tmp_workdir, monkeypatch):
        save_config({"port": 18500})
        before = (tmp_workdir / ".zer0dex.json").read_text()
        monkeypatch.setattr(sys, "argv", ["zer0dex", "init", "--port=70000"])

        with pytest.raises(SystemExit):
            cli.main()

        assert (tmp_workdir / ".zer0dex.json").read_text() == before
