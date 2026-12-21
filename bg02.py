"""Check the bundled BG02 test build or use the local qix client over BLE."""

import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
import logging
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
IMAGE = ROOT / "firmware" / "custom-bg02-v35922-test.ufw"
SHA256 = "a1c761de468a77e5ac3ff87bf545b943c4ea7b14b9282952e75c89d1db61f6f8"
EXPECTED = {
    "mandatory_upgrade_flag": ("00", "normal application"),
    "vid_pid": ("0002008c", "VID 0x0002, PID 0x008c"),
    "project_code": (b"jl_sdk_ac697_publish".hex(), "jl_sdk_ac697_publish"),
    "fw_version": ("0110021c", "1.16.2.28"),
}


def address(value):
    if not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", value):
        raise argparse.ArgumentTypeError("copy the colon-separated BLE address from scan")
    return value.upper()


def verify():
    sys.path.insert(0, str(ROOT / "scripts"))
    import inspect_bg02_ota

    if hashlib.sha256(IMAGE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("BG02 test UFW checksum mismatch. Download a fresh branch ZIP.")
    print(f"Verified {IMAGE.name} (SHA-256 {SHA256})", flush=True)
    inspect_bg02_ota.main(["--package-only", str(IMAGE)])


def show_info(qix, mac):
    # The complete sysinfo response can include the address and auth_key.
    # Keep it in memory and print only the results of the four comparisons.
    with redirect_stdout(io.StringIO()) as response:
        result = qix(["sysinfo", mac, "--kind", "target", "--json"])
    if result:
        return result
    try:
        attrs = json.loads(response.getvalue())["target_info"]["attrs"]
        values = {item["name"]: item["data"] for item in attrs}
    except (ValueError, KeyError, TypeError):
        print("Could not read target information. Stop before installing.", file=sys.stderr)
        return 3

    matches = True
    for name, (expected, description) in EXPECTED.items():
        value = values.get(name, "")
        if name == "mandatory_upgrade_flag":
            value = value[:2]  # First byte only. Some firmware returns extra bytes.
        ok = value == expected
        print(f"{'OK' if ok else 'MISSING OR DIFFERENT'}  {name} (expected {description})")
        matches &= ok
    if not matches:
        print("Stop. The target does not match the tested application.", file=sys.stderr)
        return 3
    print("RCSP fields match. This check cannot verify the PCB, About screen or free space.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action")
    commands.add_parser("verify", help="check the prebuilt UFW offline (default)")
    commands.add_parser("scan", help="list nearby BLE devices")
    commands.add_parser("info", help="read RCSP target information").add_argument("mac", type=address)
    commands.add_parser("install", help="start the experimental V35922 update").add_argument("mac", type=address)
    args = parser.parse_args(argv)

    if args.action in (None, "verify", "install"):
        try:
            verify()
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        if args.action != "install":
            return 0

    sys.path.insert(0, str(ROOT / "tools" / "qix-ble"))
    try:
        from qix_ble.cli import main as qix
    except ModuleNotFoundError as exc:
        parser.error(f"{exc}. Run python -m pip install ./tools/qix-ble")

    if args.action == "scan":
        return qix(["scan", "--all"])
    result = show_info(qix, args.mac)
    if result or args.action == "info":
        return result
    if args.action == "install":
        # sysinfo already configured the root logger. Keep E8 sizes visible
        # without enabling verbose logs for the BLE transport.
        logging.getLogger("qix_ble.rcsp_ota").setLevel(logging.INFO)
        print(f"Starting BG02 OTA on {args.mac}. Keep the badge powered and nearby.", flush=True)
        return qix(["-v", "rcsp-flash", args.mac, str(IMAGE), "--check-app",
                    "--timeout", "10", "--relink-delay", "7"])
    parser.error("unknown command")


if __name__ == "__main__":
    # qix prints Unicode progress messages, including when output goes to a log.
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
