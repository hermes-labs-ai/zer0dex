from unittest.mock import Mock, patch

import pytest

from zer0dex.cli import wait_for_server


@pytest.mark.parametrize("payload", [b"[]", b"null", b'"ready"', b"42"])
def test_non_object_health_response_keeps_waiting(payload):
    process = Mock()
    process.poll.return_value = None
    response = Mock()
    response.read.return_value = payload
    with (
        patch("zer0dex.cli.time.monotonic", side_effect=[0, 0, 2]),
        patch("zer0dex.cli.time.sleep") as sleep,
        patch("zer0dex.cli.urllib.request.urlopen", return_value=response),
    ):
        assert wait_for_server(18420, process, timeout_seconds=1) is False

    sleep.assert_called_once_with(0.2)
