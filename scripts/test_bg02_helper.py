"""Exercise the test-branch entry point without using a BLE adapter."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bg02


class HelperTests(unittest.TestCase):
    mac = "AA:BB:CC:DD:EE:FF"

    def test_default_verifies_the_shipped_file_offline(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(bg02.main([]), 0)

    def test_bad_file_stops_before_ble(self):
        with patch.object(bg02, "IMAGE", Path(__file__)), redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit):
                bg02.main(["install", self.mac])
            self.assertIn("checksum mismatch", error.getvalue())

    def test_install_requires_an_address(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bg02.main(["install", "BG02"])

    def test_only_install_can_invoke_rcsp_flash(self):
        qix = Mock()
        with patch.dict(sys.modules, {"qix_ble.cli": Mock(main=qix)}), \
                patch.object(bg02, "verify") as verify, patch.object(bg02, "show_info") as info, \
                redirect_stdout(io.StringIO()):
            qix.return_value = 0
            self.assertEqual(bg02.main(["scan"]), 0)
            qix.assert_called_once_with(["scan", "--all"])
            qix.reset_mock()
            info.return_value = 3
            self.assertEqual(bg02.main(["install", self.mac]), 3)
            info.assert_called_once_with(qix, self.mac)
            qix.assert_not_called()
            verify.assert_called_once_with()
            verify.reset_mock()
            info.return_value = 0
            self.assertEqual(bg02.main(["info", self.mac]), 0)
            qix.assert_not_called()
            qix.return_value = 3
            self.assertEqual(bg02.main(["install", self.mac.lower()]), 3)
            verify.assert_called_once_with()
            qix.assert_called_once_with(["-v", "rcsp-flash", self.mac, str(bg02.IMAGE),
                                         "--check-app", "--timeout", "10", "--relink-delay", "7"])

    def test_target_comparison_and_privacy(self):
        fields = {"mandatory_upgrade_flag": "000000", "vid_pid": "0002008c",
                  "project_code": b"jl_sdk_ac697_publish".hex(), "fw_version": "0110021c",
                  "auth_key": "PRIVATE"}

        def qix(args):
            self.assertEqual(args, ["sysinfo", self.mac, "--kind", "target", "--json"])
            attrs = [{"name": key, "data": value} for key, value in fields.items()]
            print(json.dumps({"target_info": {"attrs": attrs}}))
            return 0

        for change, expected in (({}, 0), ({"mandatory_upgrade_flag": "01"}, 3),
                                 ({"project_code": ""}, 3), ({"vid_pid": "0002008d"}, 3)):
            output = io.StringIO()
            with self.subTest(change=change), patch.dict(fields, change), \
                    redirect_stdout(output), redirect_stderr(output):
                self.assertEqual(bg02.show_info(qix, self.mac), expected)
                self.assertNotIn("PRIVATE", output.getvalue())
                self.assertNotIn("auth_key", output.getvalue())
