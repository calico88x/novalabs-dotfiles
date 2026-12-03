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

The static validation entry point is integrated with Forgejo
Actions. Remote execution acceptance remains pending.

Automated configuration and bootstrap regression suite
integration remains pending.

## Forgejo Actions

The workflow is defined in `.forgejo/workflows/ci.yaml`.

### Execution environment

The workflow consumes the shared NovaLabs CI platform through
the `novalabs-linux-amd64` runner label.

The general-purpose execution environment provides Bash, Dash,
Git, Node.js and ShellCheck.

BusyBox and Python are provisioned inside the disposable job
container using the distribution package manager.

Dependency provisioning does not modify the persistent runner,
the shared job image or any managed NovaLabs host.

### Workflow triggers

Static validation runs on pushes to main and supported
development branch patterns.

Manual execution is supported through workflow_dispatch.

Pull request event triggers and mandatory merge checks
remain pending trust-boundary and pipeline acceptance review.

### Workflow stages

1. Checkout the repository using a commit-pinned action.
2. Provision missing validation dependencies.
3. Execute the repository-owned static validation script.
4. Check the latest commit for Git whitespace errors.

Checkout credentials are not persisted.

### Security and reproducibility

The workflow requests read-only repository contents access.
No production credentials or deployment operations are required.

Distribution packages are resolved at job execution time.
Their exact versions are not currently pinned.

The initial workflow requires network access to the
distribution package repositories.

Workflow files are excluded from ChezMoi reconciliation.

### Limitations

Static validation covers the currently defined source inventory.
Rendered ChezMoi templates require separate validation.

ShellCheck enforcement currently targets error-level findings.
Warnings, informational findings and style checks remain
outside the initial enforced baseline.
