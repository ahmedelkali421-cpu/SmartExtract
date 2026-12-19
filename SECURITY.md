# Security Policy

## Supported versions

Security fixes are applied to the latest version on the `main` branch. No older release series is currently maintained.

## Reporting a vulnerability

Please do not publish exploitable details, proof-of-concept archives, or private data in a public issue.

Use GitHub's **Report a vulnerability** feature in the repository Security tab when it is available. If private vulnerability reporting is not enabled, contact the repository maintainer through the GitHub profile and request a private reporting channel before sharing technical details.

Include:
- A concise description of the issue and its impact.
- The affected version, platform, and Python version.
- Reproduction steps using harmless test files.
- Any suggested mitigation.

Please allow time for investigation and a fix before publicly disclosing a vulnerability.

## Security-sensitive areas

SmartExtract handles untrusted archive metadata and extracted file paths. Changes to path validation, DLL callbacks, extraction destinations, free-space checks, or progressive deletion should receive particular scrutiny.

Never use the experimental progressive deletion option on the only copy of important data.
