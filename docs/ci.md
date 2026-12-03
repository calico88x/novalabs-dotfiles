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

### Remote static validation acceptance

The initial Forgejo Actions execution passed on December 3, 2026.

- Validated commit: `084e97c`
- Runner task: 6
- Execution label: `novalabs-linux-amd64`
- Architecture: Linux AMD64
- Operating system: Debian 13.8
- Bash: 5.2.37
- ShellCheck: 0.10.0
- Python: 3.13.5
- BusyBox package: 1:1.37.0-6+b9
- Static validation: 23/23 passed
- Git whitespace validation: passed
- Dependency provisioning duration: 6 seconds
- Static validation duration: 1 second
- Disposable job container cleanup: verified
- Disposable job network cleanup: verified
- Telegram success notification: received

Post-execution inspection confirmed that all 15 running Kubernetes
pods remained operational without recent container restarts.

The persistent runner consumed 9.711 MiB of memory and reported
0.00% CPU utilization at the time of inspection.

These measurements establish post-execution health, not peak
resource consumption during the job.

No modifications to the shared runner configuration or execution
image were required.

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

## Configuration regression

The configuration regression job validates application policy,
theme rendering, shell environment activation, filesystem
permissions and reconciliation idempotency.

### Dependencies

- Python 3.11 or newer.
- PyYAML.
- ChezMoi 2.72.1.
- Bash and standard Linux filesystem utilities.

Python and PyYAML are provisioned through the distribution
package manager inside the disposable job container.

ChezMoi is downloaded from its pinned upstream release.

Artifact:

    chezmoi_2.72.1_linux-glibc_amd64.tar.gz

Expected SHA-256:

    9f97d32caca166e5c92160ec3a9325519809c38963121cef38173142065c981f

The artifact must pass checksum verification before extraction
and installation.

### Execution isolation

Dependency provisioning runs as container root.

Regression tests run as the unprivileged node user against an
isolated temporary copy of the committed repository.

The test process receives a clean environment and temporary HOME.
The temporary workspace is removed when the orchestration shell
exits.

No managed host configuration or production application state
is modified.

### Local regression commands

Run the following commands from a normal-user Linux development
environment with the required dependencies installed:

    python3 scripts/test-app-catalog.py
    python3 scripts/test-theme-catalog.py
    bash scripts/test-theme-env.sh
    bash scripts/test-theme-permissions.sh

### Acceptance status

Configuration regression automation has been implemented.
Remote execution acceptance remains pending.

Bootstrap regression automation remains pending.

### Limitations

Static validation covers the currently defined source inventory.
Rendered ChezMoi templates require separate validation.

ShellCheck enforcement currently targets error-level findings.
Warnings, informational findings and style checks remain
outside the initial enforced baseline.
