#!/usr/bin/env python3
"""Locally repack the proven RAM recovery for one bounded, read-only USB backup.

The existing 300-second audit image and builder stay unchanged. This distinct
profile only extends its RAM watchdog to 1800 seconds for a 16 GiB USB read.
It does not run fastboot, mount a phone filesystem, or change persistent data.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

SOURCE_SHA256 = "ecb73be4bd591f836ab1a9132e998a28fd4ef356624ba3dab1550b5a105f12ba"
SOURCE_BYTES = 63381504
WATCHDOG_SHA256 = "a5f67cab8d1f4bf927399d4b7e55254447dc18d83cd6a72309d4b2eeeb98154f"
WATCHDOG_PATH = "sbin/polaris-audit-watchdog.sh"
BACKUP_SECONDS = 1800


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def image_id(kernel, ramdisk):
    digest = hashlib.sha1()
    for part in (kernel, ramdisk, b""):
        digest.update(part)
        digest.update(struct.pack("<I", len(part)))
    return digest.digest() + bytes(12)


def repack(source, codec):
    if len(source) != SOURCE_BYTES or sha256(source) != SOURCE_SHA256:
        raise ValueError("source must be the exact physically verified audit image")
    if source[:8] != b"ANDROID!":
        raise ValueError("Android boot magic missing")
    ks, ka, rs, ra, ss, sa, ta, page, version, os_version = struct.unpack_from("<10I", source, 8)
    if (page, version, ss) != (4096, 0, 0):
        raise ValueError("only the pinned v0 layout without second stage is supported")
    align = lambda size: (size + page - 1) // page * page
    start = page + align(ks)
    if len(source) != start + align(rs):
        raise ValueError("unexpected trailing boot data")
    kernel = source[page:page + ks]
    original_ramdisk = source[start:start + rs]
    if source[576:608] != image_id(kernel, original_ramdisk):
        raise ValueError("original boot ID does not match its exact components")
    original = codec.unpack_newc(gzip.decompress(original_ramdisk))
    entries = [[name, list(fields), data] for name, fields, data in original]
    matched = [entry for entry in entries if entry[0] == WATCHDOG_PATH]
    if len(matched) != 1 or sha256(matched[0][2]) != WATCHDOG_SHA256:
        raise ValueError("original watchdog identity mismatch")
    old = matched[0][2]
    if old.count(b'"$audit_ticks" -lt 60') != 1:
        raise ValueError("original fixed watchdog loop missing")
    matched[0][2] = old.replace(b'"$audit_ticks" -lt 60', b'"$audit_ticks" -lt 360')
    ramdisk = gzip.compress(codec.pack_newc(entries), mtime=0)
    header = bytearray(source[:page])
    struct.pack_into("<I", header, 16, len(ramdisk))
    header[576:608] = image_id(kernel, ramdisk)
    result = bytes(header) + source[page:start] + ramdisk + bytes(align(len(ramdisk)) - len(ramdisk))
    # Validate the emitted archive independently of the mutable builder entries.
    actual = codec.unpack_newc(gzip.decompress(result[start:start + len(ramdisk)]))
    if len(actual) != len(original):
        raise ValueError("ramdisk entry count changed")
    changed = []
    for (name, fields, data), (oldname, oldfields, olddata) in zip(actual, original):
        if name != oldname or fields[:6] + fields[7:] != oldfields[:6] + oldfields[7:]:
            raise ValueError("unrelated ramdisk metadata changed")
        if data != olddata:
            changed.append(name)
            if name != WATCHDOG_PATH or data != old.replace(b'"$audit_ticks" -lt 60', b'"$audit_ticks" -lt 360'):
                raise ValueError("unexpected ramdisk content change")
    if changed != [WATCHDOG_PATH] or result[page:start] != source[page:start]:
        raise ValueError("kernel or ramdisk delta exceeds backup watchdog scope")
    return result, {
        "source_sha256": SOURCE_SHA256,
        "sha256": sha256(result),
        "bytes": len(result),
        "kernel_sha256": sha256(kernel),
        "init_rc_sha256": sha256(next(data for name, _, data in actual if name == "init.rc")),
        "watchdog_sha256": sha256(matched[0][2]),
        "watchdog_seconds": BACKUP_SECONDS,
        "ramdisk_changed_paths": changed,
        "kernel_and_other_ramdisk_entries_unchanged": True,
        "temporary_boot_only": True,
        "purpose": "read-only USB copy of the existing immutable iOS root",
        "device_commands_executed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new exclusive directory")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must not exist; preserve prior images and attempts")
    helper = Path(__file__).with_name("build-polaris-backup-recovery.py")
    spec = importlib.util.spec_from_file_location("polaris_backup_codec", helper)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    image, manifest = repack(args.source.read_bytes(), codec)
    manifest["builder_sha256"] = sha256(Path(__file__).read_bytes())
    manifest["codec_sha256"] = sha256(helper.read_bytes())
    args.output.mkdir(parents=True, mode=0o700)
    (args.output / "polaris-usb-root-backup.img").write_bytes(image)
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
