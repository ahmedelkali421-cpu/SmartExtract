# SmartExtract

[![Unit tests](https://github.com/ahmedelkali421-cpu/SmartExtract/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ahmedelkali421-cpu/SmartExtract/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Release](https://img.shields.io/badge/Release-v1.0.0-blue.svg)](https://github.com/ahmedelkali421-cpu/SmartExtract)

**SmartExtract** is a Windows command-line utility for integrity-checking and extracting single-file and multi-volume **RAR** archives, with disk-space monitoring for large archives.

> SmartExtract extracts files stored inside RAR archives. It does not support ZIP, 7z, TAR, ISO, or arbitrary file formats, and it does not make console-specific game builds run on Windows.

## Why SmartExtract?

Large archives can require substantial temporary disk space. SmartExtract checks the archive before extraction, monitors available storage, and preserves the original archive by default. An optional advanced mode can progressively remove consumed RAR volumes when the archive format and layout meet strict requirements.

## Features

- Extracts standard single-volume `.rar` archives.
- Automatically discovers numbered `.part1.rar`, `.part2.rar`, … volume sets.
- Recognizes the legacy `.rar`, `.r00`, `.r01`, … naming scheme.
- Runs a non-destructive integrity test before extraction.
- Rejects unsafe archive paths, including common path-traversal patterns and Windows device names.
- Monitors free disk space during extraction.
- Keeps source archive volumes by default.
- Offers an **experimental, irreversible** space-saving mode for eligible non-solid multi-volume RAR archives.

## Requirements

- 64-bit Windows.
- 64-bit Python 3.10 or newer.
- The official 64-bit `UnRAR64.dll` (UnRAR API 11).
- No third-party Python runtime packages are required.
- Password-protected/encrypted RAR archives are not currently supported.

### Obtain the UnRAR DLL

SmartExtract does **not** include `UnRAR64.dll`. Obtain the developer DLL from the official [RARLAB add-ons page](https://www.rarlab.com/rar_add.htm), and read the DLL's own terms before use or redistribution.

Place `UnRAR64.dll` beside `smartextract.py`, or provide its location using `--dll` or the `UNRAR_DLL` environment variable.

## Installation

Clone the repository:

```powershell
git clone https://github.com/ahmedelkali421-cpu/SmartExtract.git
cd SmartExtract
```

No Python packages need to be installed. Configure the DLL as described above.

## Usage

Open PowerShell in the project directory.

### Extract a regular RAR archive

```powershell
py .\smartextract.py "D:\Archives\backup.rar"
```

### Extract a multi-volume archive

Pass the **first** volume only:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar"
```

SmartExtract discovers the remaining numbered volumes in the same folder and checks that the sequence is complete.

### Choose an output directory

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --output "E:\Extracted\Movie"
```

The output directory must not already exist. Without `--output`, the program creates a new `<archive-name>_extracted` directory beside the archive.

### Specify the DLL path

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --dll "C:\Tools\UnRAR64.dll"
```

Or set it for the current PowerShell session:

```powershell
$env:UNRAR_DLL = "C:\Tools\UnRAR64.dll"
```

### Configure the free-space reserve

The default minimum free-space reserve is 8 GiB. For example, to require 12 GiB:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --reserve-gib 12
```

## Advanced: progressive volume deletion

This optional mode is for situations where the drive cannot temporarily hold both all remaining archive data and all extracted output:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --delete-consumed-parts
```

**Read these warnings carefully:**

- This mode is only for eligible **non-solid, multi-volume RAR** archives using a supported naming scheme.
- The archive and output directory must be on the same drive.
- SmartExtract performs an integrity test and a space-profile pass before starting.
- The program asks for the exact phrase `DELETE-CONSUMED-RAR-PARTS` before making changes.
- Once a volume is deleted, a power failure, disk error, or later extraction failure may make the original archive impossible to reconstruct.
- Keep a separate backup of important data. Do not use this mode on your only copy of valuable files.
- The final volume is removed only after extraction and final checks succeed.

This feature is experimental and **not safe as a substitute for a backup**. The recommended default is to omit `--delete-consumed-parts`.

## Supported archive formats

| Input | Status |
|---|---|
| Single RAR (`backup.rar`) | Supported |
| Numbered RAR volumes (`backup.part1.rar`, …) | Supported |
| Legacy RAR volumes (`backup.rar`, `backup.r00`, …) | Supported |
| ZIP, 7z, TAR, ISO, or arbitrary files | Not supported |
| `.001` split archives and other naming schemes | Not currently supported |
| Password-protected/encrypted RAR | Not currently supported |

## Troubleshooting

**`UnRAR64.dll was not found`**

Put the 64-bit DLL beside `smartextract.py`, set `UNRAR_DLL`, or pass its exact path using `--dll`.

**`Missing RAR volume`**

Place every volume in the same folder, check that numbering is consecutive, and start with `.part1.rar` rather than a middle volume.

**Not enough free space**

Choose an output directory on a drive with more free space, free up disk space, or adjust `--reserve-gib`. Do not set a reserve that is too low for your system.

**The archive is solid**

The progressive deletion mode is disabled for solid archives. Use normal extraction, which keeps the source archive intact.

## Tests

The unit tests for volume discovery and path validation do not require Windows or the UnRAR DLL:

```powershell
py -m unittest discover -s tests -v
```

The GitHub Actions workflow runs the unit tests and Python syntax compilation on Windows across supported Python versions. The actual DLL-backed extraction path still needs end-to-end testing with real RAR test archives on Windows.

## Contributing and community

Bug reports, focused improvements, and tests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Use the issue templates to report defects or suggest enhancements. All participants are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Support

For help with installation, the DLL, missing volumes, or common errors, see [SUPPORT.md](SUPPORT.md) and the [Arabic usage guide](docs/README_AR.md).

## Security

Please do not publish details of a potentially exploitable security issue in a public issue. See [SECURITY.md](SECURITY.md) for reporting guidance.

## Documentation

- [Arabic usage guide](docs/README_AR.md)
- [Changelog](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

## License

The SmartExtract wrapper code is distributed under the [MIT License](LICENSE). The official UnRAR DLL is a separate third-party component and is not included in this repository. Its ownership and licensing terms remain with RARLAB / the relevant copyright holder.

## Disclaimer

Use at your own risk. Always keep backups of important archives. No software can guarantee recovery after storage failure, power loss, or interrupted destructive operations.
