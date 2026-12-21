"""Validate BG02 application integrity on the exact bytes used for an update."""

import struct

import check_dg01_geometry as geometry

CODE_END = 0xF9000
APP_DIR = 0x1000
TRAILER = CODE_END - 32
CHIPKEY = 0xB165


def v35922_directory():
    """Reconstruct both JLFS entries from the reviewed layout, including padding."""
    def entry(name, data_crc, offset, size, flags, reserve, index):
        body = struct.pack("<HIIBBH", data_crc, offset, size, flags, reserve, index)
        body += (name + b"\0").ljust(16, b"\xff")
        return struct.pack("<H", geometry.jl_crc16(body)) + body

    child = entry(b"RESFS", 0xFFFF, *geometry.BG02_EXPECT["RESFS"],
                  geometry.RESFS_EXPECT_ATTR, geometry.RESFS_EXPECT_RES, 1)
    parent = entry(b"EXT_RESERVED", geometry.jl_crc16(child), 32, 64, 0x93, 0xFF, 0)
    return parent + child


def check_directory(block):
    if block != v35922_directory():
        raise ValueError("expected the exact 64-byte decoded BG02 V35922 EXT_RESERVED/RESFS directory")


def check_app_match(embedded, expected):
    if expected is not None and embedded != expected:
        raise ValueError("packaged app.bin differs from the current build")


def check_code(raw, expected_app=None):
    """Verify the BG02 directory, application and regular files. Return the payload end."""
    if not APP_DIR + 64 <= len(raw) <= CODE_END:
        raise ValueError("unexpected BG02 CODE length")
    if geometry.check_image(raw, CHIPKEY, "bg02"):
        raise ValueError("unexpected BG02 CODE geometry")
    decoded = bytearray(raw)
    geometry.jl_sfc_cipher(decoded, APP_DIR, len(decoded) - APP_DIR, APP_DIR, CHIPKEY)

    # The standalone inspector must verify the same directory as the packer.
    # Matching the RESFS address alone would miss altered flags or extra data.
    directory = APP_DIR + geometry._entry(decoded, APP_DIR)["esize"]
    check_directory(decoded[directory:directory + 64])
    return check_payload(decoded, expected_app)


def check_payload(decoded, expected_app=None):
    """Validate the decoded JLFS chain before using any payload bytes."""
    app = geometry._entry(decoded, APP_DIR + 32)
    if app["name"] != "app.bin":
        raise ValueError("expected app.bin at the start of the app directory")
    start = APP_DIR + app["eoff"]
    end = start + app["esize"]
    if not APP_DIR + 64 <= start < end <= min(len(decoded), TRAILER):
        raise ValueError("invalid app.bin bounds")
    expected_crc = struct.unpack_from("<H", decoded, APP_DIR + 34)[0]
    if geometry.jl_crc16(decoded[start:end]) != expected_crc:
        raise ValueError("app.bin CRC mismatch")

    check_app_match(decoded[start:end], expected_app)
    app_end = end
    cur = APP_DIR
    for _ in range(16):
        entry = geometry._entry(decoded, cur)
        end = cur + entry["esize"]
        if entry["esize"] < 32 or end > len(decoded) or end > TRAILER:
            raise ValueError("JLFS member exceeds the writable CODE payload")
        if cur == APP_DIR and app_end > end:
            raise ValueError("app.bin exceeds its parent directory")
        if entry["fl"] == 0x82:
            start = cur + entry["eoff"]
            expected_crc = struct.unpack_from("<H", decoded, cur + 2)[0]
            if not cur + 32 <= start <= end or geometry.jl_crc16(decoded[start:end]) != expected_crc:
                raise ValueError(f"{entry['name']} CRC mismatch")
        if entry["idx"]:
            break
        cur = end
    else:
        raise ValueError("unterminated JLFS chain")
    return end


def check_wired_image(code, stock):
    if len(code) != CODE_END or code[TRAILER:] != stock[TRAILER:CODE_END]:
        raise ValueError("expected a complete CODE image with the original factory trailer")
    end = check_code(code)
    if code[end:TRAILER] != b"\xff" * (TRAILER - end):
        raise ValueError("unexpected data after the CODE payload")
