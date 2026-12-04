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

Push-triggered workflow status checks are used as mandatory
pull request quality gates.

Separate pull request event triggers are intentionally not
enabled under the current trusted-contributor execution model.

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

### Starship environment regression acceptance

Acceptance was established on December 3, 2026.

- Validated commit: `e85caed`
- Execution label: `novalabs-linux-amd64`
- Execution identity: node (UID 1000, GID 1000)
- Starship version: 1.26.0
- Starship upstream commit: `fca92d8`
- Starship artifact checksum: verified
- Starship provisioning duration: 1 second
- Configuration regression execution duration: 6 seconds
- Host profiles rendered: 9/9
- Starship runtime scenarios: 81/81 passed
- Application catalog: 10 profile scenarios passed
- Theme catalog: 30 configurations validated
- Shell environment: 8 scenarios passed
- Filesystem permissions: 8 scenarios passed

The Starship regression suite validates deterministic ChezMoi
rendering, environment module placement, RGB foreground color,
environment detection and virtual environment precedence.

Runtime validation executes the actual pinned Starship binary
against isolated subprocess environments.

The initial feature commit (`c521ea5`) provisioned Starship but
omitted the regression suite invocation. Commit `e85caed`
corrected the workflow and established functional acceptance.

No modifications to the shared runner configuration or
execution image were required.

Existing mandatory CI status check names and merge governance
remain unchanged.

This acceptance establishes containerized Linux AMD64 module
behavior. Native interactive Bash activation, Conda activation
and fleet deployment acceptance require separate validation.

#### Native host acceptance

Native interactive Bash acceptance was established across
two managed Linux hosts using feature revision `92e8705`.

| Host | Profile | Architecture | Python |
|---|---|---|---|
| ops-lab-01 | any | AMD64 | 3.12.3 |
| zgx-40e6 | zgx | ARM64 | 3.13.12 |

Both hosts used Starship 1.26.0 and ChezMoi 2.72.1.

Validated behavior:

- Targeted configuration reconciliation.
- Bash initialization and syntax validation.
- Preservation of host-specific prompt palettes.
- Python interpreter version placement.
- Shared environment indicator placement and color.
- Native Python virtual environment activation and deactivation.
- Suppression of duplicate virtual environment prompt prefixes.
- Configuration convergence following reconciliation.

ZGX additionally validated:

- Existing Conda base environment detection.
- Python virtual environment precedence within Conda base.
- Restoration of the Conda indicator after venv deactivation.
- Removal of the indicator after Conda deactivation.
- Restoration of the indicator after Conda reactivation.
- Preservation of the existing Conda changeps1 setting.

Temporary virtual environments were created without pip and
removed following acceptance.

Original host configurations were backed up before deployment.
Only the managed Starship configuration and Bash initialization
files were reconciled.

No additional system packages, Conda configuration changes,
service restarts or infrastructure modifications were required.

Native acceptance covers Linux AMD64 and ARM64.
Fleet-wide reconciliation remains a separate deployment stage.
OPNsense coverage remains limited to configuration rendering
and Linux-based Starship module regression testing.

#### Fleet deployment acceptance

Following protected integration through pull request #30,
the Starship environment feature was deployed across all
nine managed Linux hosts.

- Release revision: `95cbe1b`
- Fleet deployment: 9/9 hosts successful
- Deployment failures: none reported
- Forgejo and GitHub main revisions: synchronized

Accepted hosts:

- ops-lab-01
- zgx-40e6
- Proxmox
- DockerLXC
- Pi-hole
- Lovelace
- Worker01
- UbuntuLab
- Z270

Fleet deployment used targeted ChezMoi reconciliation of
the Starship configuration and managed Bash initialization.

The existing host-specific palettes and prompt layouts
were preserved.

OPNsense remains outside native deployment acceptance.

The feature establishes consistent Python and Conda
environment presentation across the managed Linux fleet.

### Dependencies

- Python 3.11 or newer.
- PyYAML.
- ChezMoi 2.72.1.
- Bash and standard Linux filesystem utilities.
- Starship 1.26.0, matching the application catalog.

Python and PyYAML are provisioned through the distribution
package manager inside the disposable job container.

ChezMoi is downloaded from its pinned upstream release.

Artifact:

    chezmoi_2.72.1_linux-glibc_amd64.tar.gz

Expected SHA-256:

    9f97d32caca166e5c92160ec3a9325519809c38963121cef38173142065c981f

The artifact must pass checksum verification before extraction
and installation.

Starship is downloaded from its pinned upstream release.

Artifact:

    starship-x86_64-unknown-linux-musl.tar.gz

Expected SHA-256:

    b7c232b0e8249d8e55a40beb79c5c43a7d370f3f9408bd215deb0170daeaadf3

The artifact must pass checksum verification before extraction
and installation.

The Starship regression suite independently verifies the
installed version against the application catalog.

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
    python3 scripts/test-starship-environments.py

### Acceptance status

Configuration regression execution was accepted on December 3, 2026.

- Validated commit: `5554d1e`
- Runner task: 9
- Job duration: 13 seconds
- Regression execution duration: 4 seconds
- ChezMoi version: 2.72.1
- ChezMoi artifact checksum: verified
- Python version: 3.13.5
- PyYAML version: 6.0.2
- Execution identity: node (UID 1000, GID 1000)
- Application catalog: 10 profile scenarios passed
- Theme catalog: 10 profile scenarios passed
- Theme configurations: 30 validated
- Shell environment: 8 scenarios passed
- Filesystem permissions: 6 scenarios passed

Static validation and configuration regression executed
successfully as independent jobs using the same shared runner.

The runner executed both jobs sequentially, consistent with
its configured capacity of one.

## Bootstrap regression

The bootstrap regression job validates the production installer,
presentation engine, execution lifecycle, terminal compatibility,
failure handling and cleanup behavior.

### Dependencies

- Bash and POSIX shell.
- Python 3.
- Standard Linux utilities.
- Linux pseudo-terminal support.
- An unprivileged execution identity.

Real Mise and ChezMoi installations are not required.

### Execution isolation

The bootstrap regression job provisions Python inside its
disposable container and executes tests as the unprivileged
node user against an isolated committed repository snapshot.

Existing regression fixtures simulate privileged operations,
package convergence, application installation, runtime enrollment
and external downloads.

Pseudo-terminal behavior, signal handling and temporary
filesystem operations are exercised directly.

### Local regression commands

Run from a normal-user Linux development environment:

    bash scripts/test-bootstrap-ui.sh
    python3 scripts/test-bootstrap-ui-pty.py
    bash scripts/test-bootstrap-adapter.sh
    bash scripts/test-bootstrap-integration.sh
    bash scripts/test-bootstrap-runtime.sh

The runtime suite invokes the controlling-terminal apply
test helper automatically.

### Expected regression baseline

| Suite | Checkpoints |
|---|---:|
| Bootstrap presentation | 36 |
| Pseudo-terminal presentation | 17 |
| Presentation adapter | 11 |
| Installer integration | 24 |
| Runtime and lifecycle | 71 |
| Total | 159 |

### Remote acceptance

Bootstrap regression execution was accepted on December 3, 2026.

- Validated commit: `1030351`
- Runner task: 12
- Execution environment: Debian 13.8 AMD64
- Job image: novalabs-ci-job:1.0.0
- Python: 3.13.5
- Execution identity: node (UID 1000, GID 1000)
- Bootstrap presentation: 36/36 passed
- Pseudo-terminal presentation: 17/17 passed
- Presentation adapter: 11/11 passed
- Installer integration: 24/24 passed
- Runtime and lifecycle: 71/71 passed
- Combined bootstrap regression: 159/159 passed
- Regression execution duration: 30 seconds
- Observed runner execution window: 39 seconds

All three independent CI jobs completed successfully:

| Job | Runner task | Observed execution |
|---|---:|---:|
| Static validation | 10 | 9 seconds |
| Configuration regression | 11 | 13 seconds |
| Bootstrap regression | 12 | 39 seconds |

The complete runner execution window was 63 seconds,
including the intervals between job assignments.

The successful execution establishes containerized Linux
AMD64 regression acceptance in addition to the existing
Ubuntu WSL development acceptance.

No changes to the shared CI execution image or persistent
runner configuration were required.

These tests do not establish native fleet deployment acceptance.

## Negative acceptance testing

Controlled negative acceptance testing was performed on
December 3, 2026, using independent experimental branches
derived from the accepted CI implementation at `98d833b`.

Neither experiment modifies the authoritative main branch
or the healthy CI implementation branch.

### Static source defect

- Branch: `feat/ci-negative-static`
- Commit: `b0cf7ce`
- Defect: intentionally malformed Bash syntax
- Local static validation: 23 passed, 1 failed
- Remote static validation: 23 passed, 1 failed
- ShellCheck diagnostics: SC1072 and SC1073
- Validation exit status: 1
- Forgejo job result: failure

The static validator automatically discovered the defective
script and continued validating the remaining source files
before returning an unsuccessful aggregate result.

### Application policy defect

- Branch: `feat/ci-negative-config`
- Commit: `9379f2b`
- Runner task: 20
- Defect: removal of LazyDocker eligibility from the any profile
- Local static validation: 23/23 passed
- ChezMoi artifact checksum: verified
- Configuration regression: failed as expected
- Validation exit status: 1
- Forgejo job result: failure
- Telegram workflow failure notification: received

The application catalog remained syntactically valid.
The independent application eligibility assertion detected
the incorrect deployment policy.

### Acceptance conclusion

Both intentional defect detection mechanisms behaved
as expected.

Static source validation and functional configuration
regression provide complementary quality controls.

No production host reconciliation was performed during
either experiment.

Experimental branches must not be merged into main or
the healthy CI implementation branch.

## Repository-only workflow exclusion

Forgejo Actions workflow files are repository infrastructure
and must never be deployed into managed host home directories.

The `.chezmoiignore.tmpl` template unconditionally excludes
the `.forgejo/` directory and its descendants.

The application catalog regression verifies both exclusion
patterns across all ten enrollment scenarios.

The filesystem regression includes actual repository workflow
files and a synthetic managed source entry targeting `.forgejo`.

The extended filesystem suite verifies:

- Workflow exclusion across all nine host profiles.
- Preservation of existing user-owned CI workflow files.
- Absence of unexpected workflow deployment.
- Reconciliation idempotency.

The filesystem regression baseline is eight scenarios.

Remote acceptance passed on December 3, 2026.

- Commit: `4269074`
- Forgejo Actions run: 10
- Static validation: successful (9 seconds)
- Configuration regression: successful (14 seconds)
- Bootstrap regression: successful (39 seconds)
- Expanded configuration regression execution: 5 seconds
- Telegram success notification: received

The initial execution at `11b1642` detected an undefined
Python variable in the application catalog regression.

The correction restored the rendered ignore path inventory
without removing existing validation functionality.

The subsequent successful execution established acceptance
of the expanded workflow exclusion coverage.

No changes to the shared runner configuration or execution
image were required.

## Repository governance and merge enforcement

The authoritative Forgejo main branch is protected by
mandatory continuous integration quality gates.

### Branch protection policy

- Protected branch: `main`
- Direct pushes: disabled
- Force pushes: prohibited
- Integration method: pull request
- Required human approvals: zero
- Signed commits: not required
- Outdated pull requests: blocked
- Rejected reviews: block merging
- Administrator enforcement: enabled

### Required status checks

The following exact status check contexts are required:

- `NovaLabs Dotfiles CI / Static validation (push)`
- `NovaLabs Dotfiles CI / Configuration regression (push)`
- `NovaLabs Dotfiles CI / Bootstrap regression (push)`

Push-triggered commit statuses satisfy pull request merge
eligibility requirements.

Separate pull request workflow triggers are not required
for the current trusted-contributor development model.

### Positive merge eligibility acceptance

Acceptance was performed on December 3, 2026.

- Branch: `feat/forgejo-ci`
- Commit: `9d9d176`
- Static validation: successful
- Configuration regression: successful
- Bootstrap regression: successful
- All three status checks identified as required
- Pull request merge eligibility: successful

Previously failed historical commits did not prevent
integration eligibility after the current branch head
passed all required checks.

### Negative merge enforcement acceptance

- Pull request: 28
- Branch: `feat/ci-negative-merge`
- Commit: `ecc1fc6`
- Defect: intentionally malformed Bash syntax
- Static validation: failed
- Configuration regression: successful
- Bootstrap regression: independently started
- Immediate merge eligibility: blocked

Forgejo correctly identified the unsuccessful mandatory
status check and prevented immediate merge eligibility.

Independent workflow jobs continued executing despite
the static validation failure.

The experimental branch was removed from Forgejo and
the local repository without integration.

### Execution trust boundary

Branch protection establishes repository quality controls.
It is not a security isolation boundary for CI execution.

Users with repository write access can introduce workflow
definitions on development branches.

The organization runner must therefore remain restricted
to trusted repositories and contributors.

No automatic deployment or production host reconciliation
is performed by this pipeline.

### Governance acceptance limitations

Merge enforcement was verified through the Forgejo pull
request interface.

Direct-push rejection, missing-status rejection and
administrator bypass rejection were not independently
tested.

### Limitations

Static validation covers the currently defined source inventory.
Rendered ChezMoi templates require separate validation.

ShellCheck enforcement currently targets error-level findings.
Warnings, informational findings and style checks remain
outside the initial enforced baseline.
