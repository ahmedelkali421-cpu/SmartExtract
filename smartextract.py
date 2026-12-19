#!/usr/bin/env python3
"""SmartExtract: cautious RAR extraction with optional progressive volume cleanup.

This program is a RAR extractor wrapper around the official UnRAR DLL API.
It does not create RAR archives or implement the proprietary RAR compressor.
"""
from __future__ import annotations

import argparse
import ctypes
import os
import re
import shutil
import sys
from pathlib import Path, PureWindowsPath
from typing import Callable, Sequence

APP_NAME = "SmartExtract"
APP_VERSION = "1.0.0"
GIB = 1024 ** 3
SPACE_CHECK_INTERVAL = 64 * 1024 * 1024
PROFILE_MATCH_TOLERANCE = 16 * 1024 * 1024
PART_RE = re.compile(r"^(?P<prefix>.+)\.part(?P<number>\d+)\.rar$", re.IGNORECASE)
OLD_VOLUME_RE = re.compile(r"^(?P<prefix>.+)\.r(?P<number>\d{2})$", re.IGNORECASE)

# UnRAR API constants.
RAR_OM_EXTRACT = 1
RAR_TEST = 1
RAR_EXTRACT = 2
RAR_VOL_ASK = 0
RAR_VOL_NOTIFY = 1
UCM_CHANGEVOLUME = 0
UCM_PROCESSDATA = 1
UCM_CHANGEVOLUMEW = 3
ERAR_SUCCESS = 0
ERAR_END_ARCHIVE = 10
ROADF_VOLUME = 0x0001
ROADF_SOLID = 0x0008
RHDF_SPLITBEFORE = 0x0001
RHDF_SPLITAFTER = 0x0002

# WINFUNCTYPE is the required stdcall callback on Windows. The fallback allows
# helper functions and unit tests to be imported on non-Windows systems.
_CALLBACK_FACTORY = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
LPARAM = ctypes.c_ssize_t
UNRAR_CALLBACK = _CALLBACK_FACTORY(ctypes.c_int, ctypes.c_uint, LPARAM, LPARAM, LPARAM)


class RAROpenArchiveDataEx(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("ArcName", ctypes.c_char_p),
        ("ArcNameW", ctypes.c_wchar_p),
        ("OpenMode", ctypes.c_uint),
        ("OpenResult", ctypes.c_uint),
        ("CmtBuf", ctypes.c_void_p),
        ("CmtBufSize", ctypes.c_uint),
        ("CmtSize", ctypes.c_uint),
        ("CmtState", ctypes.c_uint),
        ("Flags", ctypes.c_uint),
        ("Callback", UNRAR_CALLBACK),
        ("UserData", LPARAM),
        ("OpFlags", ctypes.c_uint),
        ("CmtBufW", ctypes.c_wchar_p),
        ("MarkOfTheWeb", ctypes.c_wchar_p),
        ("MaxDiskWrite", ctypes.c_uint),
        ("MaxAllocate", ctypes.c_uint),
        ("MaxRuntime", ctypes.c_uint),
        ("Reserved", ctypes.c_uint * 20),
    ]


class RARHeaderDataEx(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("ArcName", ctypes.c_char * 1024),
        ("ArcNameW", ctypes.c_wchar * 1024),
        ("FileName", ctypes.c_char * 1024),
        ("FileNameW", ctypes.c_wchar * 1024),
        ("Flags", ctypes.c_uint),
        ("PackSize", ctypes.c_uint),
        ("PackSizeHigh", ctypes.c_uint),
        ("UnpSize", ctypes.c_uint),
        ("UnpSizeHigh", ctypes.c_uint),
        ("HostOS", ctypes.c_uint),
        ("FileCRC", ctypes.c_uint),
        ("FileTime", ctypes.c_uint),
        ("UnpVer", ctypes.c_uint),
        ("Method", ctypes.c_uint),
        ("FileAttr", ctypes.c_uint),
        ("CmtBuf", ctypes.c_void_p),
        ("CmtBufSize", ctypes.c_uint),
        ("CmtSize", ctypes.c_uint),
        ("CmtState", ctypes.c_uint),
        ("DictSize", ctypes.c_uint),
        ("HashType", ctypes.c_uint),
        ("Hash", ctypes.c_char * 32),
        ("RedirType", ctypes.c_uint),
        ("RedirName", ctypes.c_wchar_p),
        ("RedirNameSize", ctypes.c_uint),
        ("DirTarget", ctypes.c_uint),
        ("MtimeLow", ctypes.c_uint),
        ("MtimeHigh", ctypes.c_uint),
        ("CtimeLow", ctypes.c_uint),
        ("CtimeHigh", ctypes.c_uint),
        ("AtimeLow", ctypes.c_uint),
        ("AtimeHigh", ctypes.c_uint),
        ("ArcNameEx", ctypes.c_wchar_p),
        ("ArcNameExSize", ctypes.c_uint),
        ("FileNameEx", ctypes.c_wchar_p),
        ("FileNameExSize", ctypes.c_uint),
        ("Reserved", ctypes.c_uint * 982),
    ]


def norm_path(value: str | Path) -> str:
    """Normalize a path for comparisons, including case-insensitive Windows paths."""
    return os.path.normcase(os.path.abspath(os.fspath(value)))


def validate_member_name(name: str) -> None:
    """Reject absolute paths, traversal, alternate data streams and device names."""
    win_path = PureWindowsPath(name)
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10))}
    bad_component = False
    for part in win_path.parts:
        stem = part.split(".", 1)[0].upper().rstrip(" .")
        if stem in reserved:
            bad_component = True
            break
    if (
        not name or "\0" in name or win_path.is_absolute() or win_path.drive
        or name.startswith(("\\\\", "//"))
        or any(part in ("..", ".", "") for part in win_path.parts)
        or any(":" in part for part in win_path.parts)
        or bad_component
    ):
        raise RuntimeError(f"Unsafe archive path rejected: {name!r}")


def get_header_name(header: RARHeaderDataEx) -> str:
    name = header.FileNameW.split("\0", 1)[0]
    if not name:
        encoding = "mbcs" if sys.platform == "win32" else "cp1252"
        name = bytes(header.FileName).split(b"\0", 1)[0].decode(encoding, errors="replace")
    return name


def get_header_size(header: RARHeaderDataEx) -> int:
    return (int(header.UnpSizeHigh) << 32) | int(header.UnpSize)


def discover_volumes(first_archive: str | Path) -> list[Path]:
    """Find a single RAR or a contiguous .part1.rar / .part2.rar volume set.

    Also recognizes the legacy RAR naming style: name.rar, name.r00, name.r01, ...
    Other split formats (for example .001, ZIP and 7z) are intentionally not guessed.
    """
    archive = Path(first_archive).expanduser().resolve()
    if not archive.is_file():
        raise FileNotFoundError(f"Archive not found: {archive}")

    part_match = PART_RE.match(archive.name)
    if part_match:
        start = int(part_match.group("number"))
        if start != 1:
            raise ValueError("Select the first volume (the file ending in .part1.rar).")
        prefix = part_match.group("prefix")
        matching: dict[int, Path] = {}
        for candidate in archive.parent.iterdir():
            match = PART_RE.match(candidate.name)
            if match and match.group("prefix").casefold() == prefix.casefold():
                matching[int(match.group("number"))] = candidate
        if not matching or 1 not in matching:
            raise ValueError("The .part1.rar volume could not be identified.")
        last = max(matching)
        expected = list(range(1, last + 1))
        missing = [n for n in expected if n not in matching]
        if missing:
            raise ValueError("Missing RAR volume(s): " + ", ".join(f"part{n}" for n in missing))
        return [matching[n].resolve() for n in expected]

    if archive.suffix.casefold() == ".rar":
        prefix = archive.stem
        old_parts: dict[int, Path] = {}
        for candidate in archive.parent.iterdir():
            match = OLD_VOLUME_RE.match(candidate.name)
            if match and match.group("prefix").casefold() == prefix.casefold():
                old_parts[int(match.group("number"))] = candidate
        if old_parts:
            last = max(old_parts)
            expected = list(range(0, last + 1))
            missing = [n for n in expected if n not in old_parts]
            if missing:
                raise ValueError("Missing legacy RAR volume(s): " + ", ".join(f".r{n:02d}" for n in missing))
            return [archive, *(old_parts[n].resolve() for n in expected)]
        return [archive]

    raise ValueError("Select a .rar file or the first .part1.rar volume.")


def default_output_path(first_archive: Path) -> Path:
    match = PART_RE.match(first_archive.name)
    base = match.group("prefix") if match else first_archive.stem
    return first_archive.parent / f"{base}_extracted"


def load_unrar(dll_path: str | Path | None):
    if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8:
        raise RuntimeError("SmartExtract currently requires 64-bit Python on 64-bit Windows.")

    candidates: list[Path] = []
    if dll_path:
        candidates.append(Path(dll_path).expanduser())
    if os.environ.get("UNRAR_DLL"):
        candidates.append(Path(os.environ["UNRAR_DLL"]).expanduser())
    script_dir = Path(__file__).resolve().parent
    candidates.extend([
        script_dir / "UnRAR64.dll",
        script_dir / "Binary" / "x64" / "UnRAR64.dll",
        script_dir / "unrar_api" / "Binary" / "x64" / "UnRAR64.dll",
    ])
    selected = next((p.resolve() for p in candidates if p.is_file()), None)
    if selected is None:
        locations = "\n".join(f"  - {p}" for p in candidates)
        raise FileNotFoundError(
            "UnRAR64.dll was not found. Download the official DLL from RARLAB, "
            "then pass --dll PATH or set UNRAR_DLL. Checked:\n" + locations
        )

    dll = ctypes.WinDLL(str(selected))
    dll.RARGetDllVersion.argtypes = []
    dll.RARGetDllVersion.restype = ctypes.c_int
    dll.RAROpenArchiveEx.argtypes = [ctypes.POINTER(RAROpenArchiveDataEx)]
    dll.RAROpenArchiveEx.restype = ctypes.c_void_p
    dll.RARReadHeaderEx.argtypes = [ctypes.c_void_p, ctypes.POINTER(RARHeaderDataEx)]
    dll.RARReadHeaderEx.restype = ctypes.c_int
    dll.RARProcessFileW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p]
    dll.RARProcessFileW.restype = ctypes.c_int
    dll.RARCloseArchive.argtypes = [ctypes.c_void_p]
    dll.RARCloseArchive.restype = ctypes.c_int

    version = dll.RARGetDllVersion()
    if version != 11:
        raise RuntimeError(f"This build expects UnRAR DLL API 11; detected API {version}.")
    return dll, selected


def open_archive(dll, archive: Path, callback):
    name_buffer = ctypes.create_unicode_buffer(str(archive.resolve()))
    data = RAROpenArchiveDataEx()
    data.ArcNameW = ctypes.cast(name_buffer, ctypes.c_wchar_p)
    data.OpenMode = RAR_OM_EXTRACT
    data.Callback = callback
    handle = dll.RAROpenArchiveEx(ctypes.byref(data))
    if not handle:
        raise RuntimeError(f"RAROpenArchiveEx failed; OpenResult={data.OpenResult}")
    return handle, data, name_buffer


def path_is_expected(requested: str, volumes: Sequence[Path]) -> bool:
    requested_key = norm_path(requested)
    return any(norm_path(volume) == requested_key and volume.is_file() for volume in volumes)


def scan_archive(dll, volumes: Sequence[Path]):
    """Integrity-test the complete archive and measure output by volume segment."""
    state = {"processed": 0, "boundaries": [], "errors": []}

    @UNRAR_CALLBACK
    def callback(message, user_data, p1, p2):
        try:
            if message == UCM_PROCESSDATA:
                state["processed"] += max(0, int(p2))
                return 1
            if message == UCM_CHANGEVOLUMEW and p1:
                requested = ctypes.wstring_at(p1)
                if p2 == RAR_VOL_ASK:
                    return 1 if path_is_expected(requested, volumes) else -1
                if p2 == RAR_VOL_NOTIFY:
                    state["boundaries"].append((requested, state["processed"]))
                    return 1
            elif message == UCM_CHANGEVOLUME and p1 and p2 == RAR_VOL_ASK:
                requested = ctypes.string_at(p1).decode("mbcs", errors="replace")
                return 1 if path_is_expected(requested, volumes) else -1
            return 1
        except Exception as exc:  # callbacks must never leak Python exceptions into UnRAR
            state["errors"].append(repr(exc))
            return -1

    handle, open_data, name_buffer = open_archive(dll, volumes[0], callback)
    entry_count = 0
    header_total = 0
    result = -1
    close_result = -1
    try:
        archive_flags = int(open_data.Flags)
        header = RARHeaderDataEx()
        while True:
            result = dll.RARReadHeaderEx(handle, ctypes.byref(header))
            if result == ERAR_END_ARCHIVE:
                break
            if result != ERAR_SUCCESS:
                raise RuntimeError(f"RARReadHeaderEx failed during preflight: code {result}")
            member = get_header_name(header)
            validate_member_name(member)
            if int(header.RedirType) != 0:
                raise RuntimeError(f"Archive redirection/symlink entry is not supported: {member!r}")
            entry_count += 1
            header_total += get_header_size(header)
            test_result = dll.RARProcessFileW(handle, RAR_TEST, None, None)
            if test_result != ERAR_SUCCESS:
                raise RuntimeError(f"RAR_TEST failed at {member!r}: UnRAR code {test_result}")
        close_result = dll.RARCloseArchive(handle)
        handle = None
        _ = name_buffer
    finally:
        if handle:
            dll.RARCloseArchive(handle)

    if state["errors"]:
        raise RuntimeError("UnRAR callback error: " + "; ".join(state["errors"]))
    if result != ERAR_END_ARCHIVE or close_result != ERAR_SUCCESS:
        raise RuntimeError(f"Preflight did not close cleanly: read={result}, close={close_result}")

    is_multivolume = bool(archive_flags & ROADF_VOLUME)
    is_solid = bool(archive_flags & ROADF_SOLID)
    if is_multivolume != (len(volumes) > 1):
        raise RuntimeError(
            "The detected RAR volume set does not match the archive's multi-volume flag. "
            "Check that you selected the first part and all volumes are present."
        )

    expected_transitions = [norm_path(path) for path in volumes[1:]]
    actual_transitions = [norm_path(item[0]) for item in state["boundaries"]]
    if actual_transitions != expected_transitions:
        raise RuntimeError(
            "UnRAR requested a different volume sequence than was detected. "
            "This naming style may not be supported by this version."
        )
    if state["processed"] != header_total:
        raise RuntimeError(
            f"Preflight byte count mismatch: UnRAR processed {state['processed']:,} bytes, "
            f"headers report {header_total:,} bytes."
        )

    # A boundary stores the cumulative unpacked-byte count when UnRAR opens
    # the next volume. Zero-byte segments are valid and are retained.
    if len(volumes) == 1:
        segments = [state["processed"]]
    else:
        boundary_totals = [int(item[1]) for item in state["boundaries"]]
        if len(boundary_totals) != len(volumes) - 1:
            raise RuntimeError("Could not measure unpacked data at every volume transition.")
        previous = 0
        segments = []
        for point in boundary_totals + [state["processed"]]:
            segment = point - previous
            if segment < 0:
                raise RuntimeError("Invalid preflight volume byte profile.")
            segments.append(segment)
            previous = point

    return {
        "entries": entry_count,
        "unpacked": header_total,
        "processed": state["processed"],
        "segments": segments,
        "multi_volume": is_multivolume,
        "solid": is_solid,
    }


def same_drive(paths: Sequence[Path]) -> bool:
    drives = {path.resolve().drive.casefold() for path in paths}
    return len(drives) == 1 and bool(next(iter(drives)))


def extract_archive(
    dll,
    volumes: Sequence[Path],
    destination: Path,
    profile: dict,
    reserve_bytes: int,
    delete_consumed_parts: bool,
) -> None:
    current_index = 0
    total_unpacked = 0
    segment_unpacked = 0
    entries_done = 0
    callback_errors: list[str] = []
    bytes_since_space_check = 0
    last_progress = 0
    total_expected = int(profile["unpacked"])
    expected_segments = profile["segments"]

    @UNRAR_CALLBACK
    def callback(message, user_data, p1, p2):
        nonlocal current_index, total_unpacked, segment_unpacked
        nonlocal bytes_since_space_check, last_progress
        try:
            if message == UCM_PROCESSDATA:
                amount = max(0, int(p2))
                total_unpacked += amount
                segment_unpacked += amount
                bytes_since_space_check += amount
                if bytes_since_space_check >= SPACE_CHECK_INTERVAL:
                    free = shutil.disk_usage(destination).free
                    if free < reserve_bytes + amount:
                        raise RuntimeError(
                            f"Free space fell below the safety reserve ({free / GIB:.2f} GiB)."
                        )
                    bytes_since_space_check = 0
                if total_unpacked - last_progress >= GIB:
                    free_gib = shutil.disk_usage(destination).free / GIB
                    print(
                        f"[SPACE] {total_unpacked / GIB:.1f} / {total_expected / GIB:.1f} GiB; "
                        f"free {free_gib:.1f} GiB",
                        flush=True,
                    )
                    last_progress = total_unpacked
                return 1

            if message == UCM_CHANGEVOLUMEW and p1:
                requested = ctypes.wstring_at(p1)
                requested_path = Path(requested)
                if p2 == RAR_VOL_ASK:
                    return 1 if path_is_expected(requested, volumes) else -1
                if p2 == RAR_VOL_NOTIFY:
                    next_index = current_index + 1
                    if next_index >= len(volumes):
                        raise RuntimeError(f"Unexpected extra volume requested: {requested}")
                    if norm_path(requested_path) != norm_path(volumes[next_index]):
                        raise RuntimeError(
                            f"Unexpected next volume: {requested}; expected {volumes[next_index]}"
                        )
                    if not requested_path.is_file():
                        raise RuntimeError(f"Next volume is missing: {requested_path}")

                    previous = volumes[current_index]
                    if delete_consumed_parts:
                        expected_current = int(expected_segments[current_index])
                        if abs(segment_unpacked - expected_current) > PROFILE_MATCH_TOLERANCE:
                            raise RuntimeError(
                                f"Measured output for {previous.name} differs from preflight "
                                f"({segment_unpacked:,} vs {expected_current:,} bytes)."
                            )
                        previous_size = previous.stat().st_size
                        current_free = shutil.disk_usage(destination).free
                        projected_free = current_free + previous_size
                        next_segment = int(expected_segments[next_index])
                        if projected_free < next_segment + reserve_bytes:
                            raise RuntimeError(
                                "Not enough projected space to safely continue after deleting "
                                f"{previous.name}. Projected free: {projected_free / GIB:.2f} GiB; "
                                f"next segment: {next_segment / GIB:.2f} GiB; "
                                f"reserve: {reserve_bytes / GIB:.2f} GiB."
                            )
                        previous.unlink()
                        print(
                            f"[SPACE-SAVING] Opened {requested_path.name}; removed consumed "
                            f"{previous.name} ({previous_size / GIB:.2f} GiB).",
                            flush=True,
                        )
                    current_index = next_index
                    segment_unpacked = 0
                    return 1

            elif message == UCM_CHANGEVOLUME and p1 and p2 == RAR_VOL_ASK:
                requested = ctypes.string_at(p1).decode("mbcs", errors="replace")
                return 1 if path_is_expected(requested, volumes) else -1
            return 1
        except Exception as exc:
            callback_errors.append(str(exc))
            print(f"\n[ABORT] {exc}", flush=True)
            return -1

    destination.mkdir(parents=False, exist_ok=False)
    destination_arg = str(destination) + os.sep
    handle = None
    result = -1
    close_result = -1
    try:
        handle, open_data, name_buffer = open_archive(dll, volumes[0], callback)
        if bool(int(open_data.Flags) & ROADF_VOLUME) != (len(volumes) > 1):
            raise RuntimeError("RAR volume flags changed between preflight and extraction.")
        if delete_consumed_parts and (not (int(open_data.Flags) & ROADF_VOLUME) or int(open_data.Flags) & ROADF_SOLID):
            raise RuntimeError("Space-saving deletion requires a non-solid multi-volume RAR archive.")

        header = RARHeaderDataEx()
        while True:
            result = dll.RARReadHeaderEx(handle, ctypes.byref(header))
            if result == ERAR_END_ARCHIVE:
                break
            if result != ERAR_SUCCESS:
                raise RuntimeError(f"RARReadHeaderEx failed: code {result}")
            member = get_header_name(header)
            validate_member_name(member)
            if int(header.RedirType) != 0:
                raise RuntimeError(f"Archive redirection/symlink entry is not supported: {member!r}")
            member_size = get_header_size(header)
            result = dll.RARProcessFileW(handle, RAR_EXTRACT, destination_arg, None)
            if result != ERAR_SUCCESS:
                detail = "; ".join(callback_errors)
                raise RuntimeError(f"Extraction failed at {member!r}; UnRAR code={result}. {detail}")
            entries_done += 1
            print(f"[{entries_done}/{profile['entries']}] Extracted: {member} ({member_size / GIB:.3f} GiB)", flush=True)

        close_result = dll.RARCloseArchive(handle)
        handle = None
        _ = name_buffer
    finally:
        if handle:
            dll.RARCloseArchive(handle)

    if callback_errors:
        raise RuntimeError("Extraction callback error: " + "; ".join(callback_errors))
    if result != ERAR_END_ARCHIVE or close_result != ERAR_SUCCESS:
        raise RuntimeError(f"Extraction did not finish cleanly: read={result}, close={close_result}")
    if entries_done != profile["entries"] or total_unpacked != total_expected:
        raise RuntimeError(
            f"Final verification mismatch: entries {entries_done}/{profile['entries']}, "
            f"bytes {total_unpacked:,}/{total_expected:,}."
        )
    if current_index != len(volumes) - 1:
        raise RuntimeError("Extraction ended before all expected archive volumes were opened.")
    if abs(segment_unpacked - int(expected_segments[-1])) > PROFILE_MATCH_TOLERANCE and delete_consumed_parts:
        raise RuntimeError("Final volume output differs from the tested preflight profile.")

    if delete_consumed_parts:
        final_volume = volumes[-1]
        if not final_volume.is_file():
            raise RuntimeError(f"Final archive volume is unexpectedly missing: {final_volume}")
        final_volume.unlink()
        print(f"[SPACE-SAVING] Removed final consumed volume: {final_volume.name}", flush=True)

    print("\nSUCCESS: extraction completed.")
    print(f"Destination: {destination}")
    print(f"Entries: {entries_done}")
    print(f"Unpacked bytes: {total_unpacked:,}")
    print(f"Archive parts deleted: {len(volumes) if delete_consumed_parts else 0}")
    print(f"Free space remaining: {shutil.disk_usage(destination).free / GIB:.2f} GiB")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smartextract",
        description="Test and extract single or multi-volume RAR archives safely.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("archive", help="A .rar archive or the first .part1.rar volume")
    parser.add_argument("-o", "--output", type=Path, help="New extraction directory")
    parser.add_argument("--dll", type=Path, help="Path to official 64-bit UnRAR64.dll")
    parser.add_argument("--reserve-gib", type=float, default=8.0,
                         help="Minimum free-space reserve to keep on the destination drive")
    parser.add_argument("--delete-consumed-parts", action="store_true",
                         help="IRREVERSIBLE: delete each RAR volume after UnRAR has moved to the next")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.reserve_gib < 0:
            raise ValueError("--reserve-gib must be zero or greater.")
        first_archive = Path(args.archive).expanduser().resolve()
        volumes = discover_volumes(first_archive)
        destination = (args.output.expanduser().resolve() if args.output
                       else default_output_path(first_archive).resolve())
        if destination.exists():
            raise FileExistsError(
                f"Destination already exists: {destination}. Choose a new output folder."
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        if args.delete_consumed_parts:
            if len(volumes) < 2:
                raise ValueError("--delete-consumed-parts only applies to multi-volume RAR archives.")
            if not same_drive([destination, *volumes]):
                raise ValueError(
                    "Space-saving deletion requires the archive volumes and output directory "
                    "to be on the same Windows drive."
                )

        reserve_bytes = int(args.reserve_gib * GIB)
        dll, dll_location = load_unrar(args.dll)
        print(f"{APP_NAME} {APP_VERSION}")
        print(f"UnRAR DLL: {dll_location} (API {dll.RARGetDllVersion()})")
        print(f"Archive: {volumes[0]}")
        print(f"Volumes detected: {len(volumes)}")
        print(f"Destination: {destination}")
        print(f"Minimum free-space reserve: {args.reserve_gib:.2f} GiB")
        print("\nRunning non-destructive archive integrity test...")
        profile = scan_archive(dll, volumes)
        print(
            f"Preflight passed: {profile['entries']} entries; "
            f"{profile['unpacked']:,} unpacked bytes; "
            f"{'solid' if profile['solid'] else 'non-solid'} archive."
        )
        free = shutil.disk_usage(destination.parent).free
        print(f"Free space before extraction: {free / GIB:.2f} GiB")

        if args.delete_consumed_parts:
            if profile["solid"]:
                raise RuntimeError("Space-saving deletion is disabled for solid RAR archives.")
            if free < profile["segments"][0] + reserve_bytes:
                raise RuntimeError("Not enough free space for the first volume's output plus reserve.")
            print("\nWARNING: SPACE-SAVING MODE IS IRREVERSIBLE.")
            print("Previously consumed RAR parts will be permanently deleted as extraction advances.")
            print("If the computer loses power or extraction fails, the full original archive may be lost.")
            confirmation = input("Type exactly DELETE-CONSUMED-RAR-PARTS to continue: ").strip()
            if confirmation != "DELETE-CONSUMED-RAR-PARTS":
                print("Cancelled. No files were extracted and no RAR parts were deleted.")
                return 0
        else:
            if free < profile["unpacked"] + reserve_bytes:
                raise RuntimeError(
                    "Not enough free space for a normal extraction. "
                    "Use another destination drive or review --reserve-gib. "
                    "The safer default keeps the original archive intact."
                )

        extract_archive(
            dll=dll,
            volumes=volumes,
            destination=destination,
            profile=profile,
            reserve_bytes=reserve_bytes,
            delete_consumed_parts=args.delete_consumed_parts,
        )
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted by user. The output folder may contain partial files.", file=sys.stderr)
        print("Any RAR parts deleted in space-saving mode cannot be restored automatically.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        print("The output folder may contain partial files; inspect it before retrying.", file=sys.stderr)
        print("Do not manually delete remaining RAR parts unless you have another copy.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())