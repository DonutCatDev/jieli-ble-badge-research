# BG02 wireless install test

For the **LJ733_MB_V1.5** badge running factory **V35922** with **2 MiB flash**
and a **240 × 240 ST7789P3** display. This branch is for the
[wireless installation test in issue #13](https://github.com/ElectronicCats/jieli-ble-badge-research/issues/13#issuecomment-7921498204).
You can use the prebuilt image without a stock dump, compiler or SDK.

**[Download the test branch ZIP](https://github.com/DonutCatDev/jieli-ble-badge-research/archive/refs/heads/bg02-ota-metadata.zip)**
· [UFW only](https://raw.githubusercontent.com/DonutCatDev/jieli-ble-badge-research/bg02-ota-metadata/firmware/custom-bg02-v35922-test.ufw)
· [Build from the 64-byte directory](#build-from-the-64-byte-directory)

> [!WARNING]
> **An interrupted or incompatible update can leave the badge unable to boot.**
> The loader writes into the resource partition. The downloaded files cannot
> confirm free space on your badge. Without a backup and wired recovery you
> could permanently lose the stock firmware, settings or the use of the badge.
> [Back up your unit first](docs/bg02-hardware.md#physical-access-and-firmware-acquisition)
> if you need a way back. A BLE-only restore has not been verified.

A [tester in issue #13](https://github.com/ElectronicCats/jieli-ble-badge-research/issues/13#issuecomment-7955242474)
installed this **BG02 UPDATE** image directly from V35922 on Windows 11.
Touch and both buttons worked after reboot. The tester used a local wrapper
to retry a missed device query. This branch now handles that case in the client.

Stop if you have a DG01, E87, XL9853 display or a different board revision.
The name `BG02` alone cannot identify the hardware.

## 1. Check the download offline

Extract the **branch ZIP** and open a terminal in the folder containing
`bg02.py`. Use Python 3.10 or newer. The first command needs no dependencies
or Bluetooth connection.

```sh
python bg02.py
```

Use `py -3` on Windows or `python3` on Linux if that is how you start Python.
Look for `Verified custom-bg02-v35922-test.ufw`, `BG02 geometry OK` and
`Loader fits both nominal limits`. The package-only warning is expected.
Stop on any error. The script uses only the bundled app-only UFW and checks
its SHA-256 again before installing.

<details>
<summary>Verify a standalone UFW download</summary>

File size is 1,217,760 bytes. Compare the SHA-256 with the output of
`Get-FileHash .\custom-bg02-v35922-test.ufw` in PowerShell or
`sha256sum custom-bg02-v35922-test.ufw` on Linux.

```text
a1c761de468a77e5ac3ff87bf545b943c4ea7b14b9282952e75c89d1db61f6f8
```

The instructions below use the branch ZIP, which includes this UFW and
the matching BLE client. Never flash the 64-byte .bin file.

</details>

## 2. Find your badge

Use a Windows or Linux computer with Bluetooth Low Energy. The earlier
hardware trials used Windows. Charge the badge, unplug its charger and
turn off Bluetooth on any phone that might reconnect. Keep the badge nearby.

Open a virtual environment using the commands for your system. Run the
remaining steps in the same terminal. No activation is needed.

**Windows PowerShell**

```powershell
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install ./tools/qix-ble
& $python bg02.py scan
```

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ./tools/qix-ble
.venv/bin/python bg02.py scan
```

Copy the badge's address from the scan. Replace `AA:BB:CC:DD:EE:FF` below.
The following step reads target information without starting an update.
The helper shows only the four comparisons and omits the raw response.

```powershell
# Windows PowerShell
$badge = 'AA:BB:CC:DD:EE:FF'
& $python bg02.py info $badge
```

```sh
# Linux
badge='AA:BB:CC:DD:EE:FF'
.venv/bin/python bg02.py info "$badge"
```

Look for **four OK lines**. Check the PCB and About screen yourself against the
[tested unit](docs/bg02-hardware.md#identified-hardware). Stop if any field is
missing or different, or you cannot confirm which badge you selected.

| Where to look | Expected before the first install |
| --- | --- |
| PCB and About screen | `LJ733_MB_V1.5` and `V35922` |
| `mandatory_upgrade_flag` | First byte `00` (normal application) |
| `vid_pid` | `vid=0x0002, pid=0x008c` |
| `project_code` | `jl_sdk_ac697_publish` |
| `fw_version` | `fw=1.16.2.28` |

If the first read times out, the client makes up to three attempts in total
on the same connection. It ignores unrelated notifications while waiting.
If `info` fails, check the connection and repeat `info` before installing.
These fields cannot establish the physical flash layout. Avoid `--probe-only`.
The badge can start preparing the loader as soon as it accepts an update inquiry.

## 3. Start the wireless install

**This step writes to the badge.** Run only the command for your system.
Keep the computer awake and the badge powered throughout both transfers.

```powershell
# Windows PowerShell
& $python bg02.py install $badge
```

```sh
# Linux
.venv/bin/python bg02.py install "$badge"
```

The helper repeats the four comparisons, stops on a mismatch, then reconnects
with the local `qix rcsp-flash --check-app` client. It checks application mode
again before the first inquiry. You must check the hardware and About screen
yourself. On Linux the client may refresh the Bluetooth bond.

| Stage | What to watch for |
| --- | --- |
| Loader | `E8 notify-size=68714` and `E6=0x80` |
| Reconnect | The badge disconnects and may change address. Let the client reconnect automatically. |
| Application | `E8 notify-size=1007616` and `E6=0x00` |
| Reboot | Swipe into **BADGE TOOL** and open **Settings → Update**. Look for **BG02 UPDATE**. |

The transfer sizes are for the bundled UFW. This helper is for a
first install. For later updates see [custom-to-custom OTA](docs/bg02-hardware.md#custom-to-custom-updates).

The progress percentage can jump ahead. Confirm the new screen after reboot.
After `E6=0x80` the client stops if it cannot find or confirm the loader
or if the second transfer fails. It never restarts the first inquiry.
**Do not immediately rerun install.** A badge in loader mode needs the
second transfer. Keep the device powered and review the
[trial and interruption notes](docs/bg02-hardware.md#windows-ota-trial).

## Report the result

Please [reply on issue #13](https://github.com/ElectronicCats/jieli-ble-badge-research/issues/13)
with your OS, PCB revision, starting firmware, both E8 sizes and E6 results,
and whether the new screen, touch and both buttons work. If it failed, include
the last stage and error. Remove device addresses, identifiers and keys.
Keep raw logs and backups private.

## Build from the 64-byte directory

Skip this section if you're testing the prebuilt UFW. For a source build,
use a Git checkout of this branch so the setup script can fetch the SDK.

```sh
git clone --branch bg02-ota-metadata --single-branch https://github.com/DonutCatDev/jieli-ble-badge-research.git
cd jieli-ble-badge-research
scripts/setup-badge-build.sh
scripts/build-badge-fw.sh --board bg02 --ota ../custom-bg02.ufw --bg02-directory firmware/bg02-v35922-resfs.bin
```

The [64-byte file](firmware/bg02-v35922-resfs.bin) contains two partition
entries. Using it with the same Windows build produced a UFW byte-for-byte
identical to packaging with the full dump. Only the dump workflow checks the
factory application and erased ranges in the backup. Linux compilation remains
unverified. See [Windows build and packaging](docs/bg02-hardware.md#windows-build)
and [what the directory checks](docs/bg02-hardware.md#packaging-without-a-dump).

[Hardware and recovery](docs/bg02-hardware.md) · [General research and credits](README-research.md) · [Disclaimer](DISCLAIMER.md) · [License](LICENSE)
