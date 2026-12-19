# Contributing to SmartExtract

Thank you for considering a contribution.

## Before you start

- Search existing issues and pull requests before opening a new one.
- For bugs, include the exact command, Python version, Windows version, expected result, and the complete error output.
- Never attach copyrighted archives, private files, passwords, or the UnRAR DLL to an issue or pull request.

## Development setup

1. Install 64-bit Python 3.10 or newer.
2. Clone the repository.
3. Install the project in editable mode if you want to use the command entry point:

   ```powershell
   py -m pip install -e .
   ```

4. The unit tests do not require the UnRAR DLL:

   ```powershell
   py -m unittest discover -s tests -v
   ```

The actual extraction path requires 64-bit Windows and the separately obtained official UnRAR DLL. Do not commit the DLL.

## Pull request guidelines

- Keep changes focused and explain the problem they solve.
- Add or update unit tests for changed behavior.
- Run the test suite and syntax compilation before submitting:

  ```powershell
  py -m unittest discover -s tests -v
  py -m py_compile smartextract.py
  ```

- Update README documentation when command-line behavior changes.
- Clearly describe any behavior that can delete or modify user data.
- Do not weaken path validation, free-space checks, or confirmation steps without a documented security review.

## Scope

SmartExtract currently targets RAR archives on 64-bit Windows. New archive formats, operating systems, or changes to progressive deletion require design discussion and dedicated tests before implementation.
