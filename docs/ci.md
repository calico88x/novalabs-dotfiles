# NovaLabs Dotfiles — Continuous Integration

## Purpose

NovaLabs Dotfiles maintains repository-owned validation logic
that can execute independently of the CI orchestration platform.

Forgejo is the authoritative repository and CI orchestration
platform. GitHub remains the public repository mirror.

## Static validation

The static validation entry point is:

    bash scripts/validate-static.sh

Run this command from a Linux development environment or WSL.

### Requirements

- Bash
- Dash
- BusyBox
- ShellCheck
- Python 3

### Validation scope

- POSIX shell syntax using Dash and BusyBox ash.
- Bash syntax validation.
- Error-level ShellCheck analysis.
- Python syntax validation.
- Python script shebang validation.
- Aggregate failure reporting.

The validation script returns zero on success and a nonzero
exit status on failure.

Static validation does not execute the production installer,
install applications, or modify managed host configuration.

### Initial acceptance

The initial AMD64 WSL validation passed all 23 files:

- 6 POSIX shell files.
- 12 Bash files, including the validation entry point.
- 5 Python files.

Forgejo Actions integration and automated regression suite
execution remain pending.

### Limitations

Static validation covers the currently defined source inventory.
Rendered ChezMoi templates require separate validation.

ShellCheck enforcement currently targets error-level findings.
Warnings, informational findings and style checks remain
outside the initial enforced baseline.
