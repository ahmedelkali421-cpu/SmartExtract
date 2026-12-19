# SmartExtract

**SmartExtract** is a Windows command-line tool for checking and extracting single-file and multi-volume **RAR** archives. It was designed for large archives where disk space needs to be monitored carefully.

> SmartExtract extracts files stored inside RAR archives. It does not extract arbitrary file formats such as ZIP or 7z, and it does not make an Xbox, console, or other platform-specific game build run on Windows.

## Features

- Supports a normal `.rar` archive.
- Detects multi-volume `.part1.rar`, `.part2.rar`, ... sets automatically.
- Also recognizes the older RAR naming style: `archive.rar`, `archive.r00`, `archive.r01`, ...
- Performs a non-destructive integrity test before extraction.
- Checks archive paths to reject common path-traversal and Windows device-name attacks.
- Monitors free disk space while extracting.
- Keeps the original archive intact by default.
- Offers an **experimental, irreversible** option to remove already-consumed RAR volumes while extracting non-solid multi-volume archives.

## Requirements

- 64-bit Windows.
- 64-bit Python 3.10 or newer.
- The official 64-bit `UnRAR64.dll` (UnRAR API 11).
- No runtime third-party Python packages are required.
- Password-protected/encrypted RAR archives are not currently supported.

### Get the UnRAR DLL

SmartExtract does **not** include `UnRAR64.dll` in this repository. Download the developer DLL from the official [RARLAB add-ons page](https://www.rarlab.com/rar_add.htm), and review the DLL's own terms before using or redistributing it.

You can either put `UnRAR64.dll` beside `smartextract.py`, or specify its location with `--dll` (or the `UNRAR_DLL` environment variable).

## Usage

Open PowerShell in the project folder.

### Extract a regular RAR archive

```powershell
py .\smartextract.py "D:\Archives\backup.rar"
```

### Extract a multi-volume archive

Pass the **first** volume only:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar"
```

SmartExtract finds the remaining `movie.partN.rar` files in the same folder and checks that the sequence is complete.

### Choose an output folder

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --output "E:\Extracted\Movie"
```

The output folder must not already exist. If `--output` is omitted, SmartExtract creates a new `<archive-name>_extracted` folder beside the archive.

### Specify the DLL

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --dll "C:\Tools\UnRAR64.dll"
```

Alternatively, set it once for the current PowerShell session:

```powershell
$env:UNRAR_DLL = "C:\Tools\UnRAR64.dll"
```

### Preserve free disk space

The default minimum free-space reserve is 8 GiB. Change it with:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --reserve-gib 12
```

## Advanced: progressive volume deletion (dangerous)

The optional mode below is intended only for users who cannot temporarily hold both the remaining archive and all extracted data:

```powershell
py .\smartextract.py "D:\Archives\movie.part1.rar" --delete-consumed-parts
```

Important:

- It works only with **non-solid, multi-volume RAR** archives using a recognized volume naming scheme.
- The archive and output directory must be on the same drive.
- SmartExtract performs an integrity test and measures the output associated with each volume before offering this mode.
- It asks for the exact phrase `DELETE-CONSUMED-RAR-PARTS` before starting.
- Once a volume has been deleted, a power failure, disk error, or later extraction error can make the original archive unrecoverable. Keep another copy of important data.
- The final volume is removed only after extraction and final checks complete successfully.

This mode is experimental and should not be used with valuable data unless you have a separate backup. The safe default is to omit `--delete-consumed-parts`.

## Supported input naming

| Input type | Example | Status |
|---|---|---|
| Single RAR | `backup.rar` | Supported |
| Numbered RAR volumes | `backup.part1.rar`, `backup.part2.rar`, ... | Supported |
| Legacy RAR volumes | `backup.rar`, `backup.r00`, `backup.r01`, ... | Supported |
| ZIP / 7z / TAR / ISO / arbitrary files | `backup.zip` | Not supported |
| Other split naming formats | `backup.001` | Not currently supported |
| Password-protected archives | `backup.rar` with a password | Not currently supported |

## Troubleshooting

**`UnRAR64.dll was not found`**

Pass its exact location using `--dll`, or put the DLL beside `smartextract.py`.

**`Missing RAR volume`**

Make sure all parts are in the same folder and have consecutive part numbers. Start with `.part1.rar`, not a middle part.

**`Not enough free space`**

Choose another output drive, free up space, or adjust `--reserve-gib`. Do not lower the reserve unless you understand the risk of filling the drive.

**`Solid archive` in space-saving mode**

The optional deletion mode is disabled for solid archives. Use normal extraction to a drive with enough free space; the original archive will be preserved.

## Run tests

The unit tests for path validation and volume discovery do not need Windows or the UnRAR DLL:

```powershell
py -m unittest discover -s tests -v
```

The actual DLL extraction path requires Windows and has not been exercised by the cross-platform unit tests in this repository.

## License

The SmartExtract wrapper code is provided under the MIT License; see [LICENSE](LICENSE). The official UnRAR DLL is a separate third-party component and is not included here. Its ownership and licensing terms remain with RARLAB / the relevant copyright holder.

## Disclaimer

Use at your own risk. Always keep a backup of important archives. No software can guarantee recovery after storage failure, power loss, or interrupted destructive operations.