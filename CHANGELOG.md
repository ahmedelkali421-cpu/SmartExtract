# Changelog

Notable changes to SmartExtract are documented here.

## [1.0.0] - 2026-12-19

### Added
- Windows command-line wrapper around the official UnRAR DLL API.
- Single-volume and multi-volume RAR discovery.
- Support for numbered `.partN.rar` and legacy `.rar/.r00/.r01` volume naming.
- Non-destructive integrity preflight and free-space monitoring.
- Archive member path validation.
- Safe-by-default extraction that preserves source archives.
- Experimental progressive deletion for eligible non-solid multi-volume archives.
- Unit tests, Windows GitHub Actions workflow, documentation, and MIT license for the wrapper code.

### Limitations
- ZIP, 7z, TAR, ISO, and other non-RAR formats are not supported.
- Encrypted/password-protected archives are not currently supported.
- DLL-backed end-to-end extraction testing should be performed on Windows with controlled test archives.
