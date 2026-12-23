"""Run both RCSP phases against scripted app and loader connections."""
from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from qix_ble.cli import build_parser
from qix_ble.errors import BleConnectionError
from qix_ble.rcsp_frame import RcspFrame
from tests.conftest import MockTransport


APP = "00:00:00:00:00:01"
LOADER = "00:00:00:00:00:02"


def commands(transport):
    return [RcspFrame.decode(raw).cmd for raw in transport.ae01_sent]


@pytest.mark.parametrize("failure,expected_code", [
    ("missing", 2), ("application", 3), ("no_mode", 2),
    ("disconnect", 2), ("timeout", 2), ("success", 0),
])
def test_loader_never_restarts_application_inquiry(monkeypatch, tmp_path, failure, expected_code):
    app = MockTransport()
    app.queue_rcsp_responses(
        RcspFrame(0, 0x03, bytes.fromhex("00 00 02 09 00")),  # normal app
        RcspFrame(0, 0xE1, bytes.fromhex("00 01 00000000 0000")),
        RcspFrame(0, 0xE2, bytes.fromhex("00 02 00")),
        RcspFrame(0, 0xE6, bytes.fromhex("00 03 80")),  # staged
        RcspFrame(0, 0x0B, bytes.fromhex("00 04 01")),
    )
    loader = MockTransport()
    if failure != "no_mode":
        mode = 0 if failure == "application" else 1
        loader.queue_rcsp_response(RcspFrame(0, 0x03, bytes([0, 0, 2, 9, mode])))
    if failure == "success":
        loader.queue_rcsp_responses(
            RcspFrame(0, 0xE6, bytes.fromhex("00 01 00")),
            RcspFrame(0, 0xE7, bytes.fromhex("00 02 00")),
        )
    elif failure == "disconnect":
        loader.recv_rcsp_frame = Mock(side_effect=[
            loader.recv_rcsp_frame(), BleConnectionError("loader link lost"),
        ])
    # An empty mock receive queue raises the same timeout as the BLE transport.
    connections = []

    def connect(address):
        connections.append(address)
        return nullcontext({APP: app, LOADER: loader}[address])

    monkeypatch.setenv("QIX_NO_PAIR", "1")
    monkeypatch.setattr("qix_ble.cli.QixTransport", connect)
    monkeypatch.setattr("qix_ble.auth.AuthSession", Mock())
    discover = Mock(return_value=None if failure == "missing" else LOADER)
    monkeypatch.setattr("qix_ble.cli._find_loader", discover)
    image = tmp_path / "test.ufw"
    image.write_bytes(b"test image")
    args = build_parser().parse_args([
        "rcsp-flash", APP, str(image), "--check-app", "--relink-delay", "0",
    ])
    assert args.func(args) == expected_code
    discover.assert_called_once_with(APP, timeout=40.0)
    assert connections == ([APP] if failure == "missing" else [APP, LOADER])
    assert commands(app) == [0x03, 0xE1, 0xE2, 0xE3, 0x0B]
    assert commands(loader) == {
        "missing": [],
        "application": [0x03],
        "no_mode": [0x03, 0x03, 0x03],
        "disconnect": [0x03, 0xE3],
        "timeout": [0x03, 0xE3, 0xE6],
        "success": [0x03, 0xE3, 0xE7],
    }[failure]
