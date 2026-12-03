#!/usr/bin/env bash
# Static repository validation for local development and CI.
# Does not execute installers or modify managed host configuration.

set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$ROOT"

export LC_ALL=C.UTF-8

shopt -s nullglob

passed=0
failed=0

printf '%s\n' \
    "NovaLabs static repository validation" \
    "============================================================"

# Fail explicitly when the validation environment is incomplete.
for tool in bash dash busybox shellcheck python3; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'ERROR: Required tool not found: %s\n' "$tool" >&2
        exit 1
    fi
done

printf '\n=== Toolchain ===\n'
bash --version | sed -n '1p'
shellcheck --version
python3 --version

record_result() {
    local status="$1"
    local file="$2"

    if [[ "$status" -eq 0 ]]; then
        printf 'PASS: %s\n' "$file"
        passed=$((passed + 1))
    else
        printf 'FAIL: %s\n' "$file" >&2
        failed=$((failed + 1))
    fi
}

validate_posix() {
    local file="$1"
    local status=0

    dash -n "$file" || status=1
    busybox ash -n "$file" || status=1
    shellcheck --shell=sh --severity=error "$file" || status=1

    record_result "$status" "$file"
}

validate_bash() {
    local file="$1"
    local status=0

    bash -n "$file" || status=1
    shellcheck --shell=bash --severity=error "$file" || status=1

    record_result "$status" "$file"
}

printf '\n=== POSIX shell validation ===\n'

for file in \
    install.sh \
    modify_dot_bashrc \
    modify_dot_gitconfig \
    .chezmoiscripts/run_before_20-migrate-btop-config.sh \
    scripts/lib/bootstrap-ui.sh \
    scripts/preview-bootstrap-ui.sh
do
    validate_posix "$file"
done

printf '\n=== Bash validation ===\n'

for file in \
    private_dot_config/novalab/bash/*.sh \
    scripts/test-*.sh \
    scripts/validate-static.sh
do
    validate_bash "$file"
done

printf '\n=== Python validation ===\n'

for file in scripts/*.py; do
    status=0

    python3 - "$file" <<'PYTHON' || status=1
import ast
import sys
from pathlib import Path

path = Path(sys.argv[1])
data = path.read_bytes()

if not data.startswith(b"#!"):
    raise SystemExit(f"Invalid shebang: {path}")

ast.parse(data, filename=str(path))
PYTHON

    record_result "$status" "$file"
done

printf '\n%s\n' \
    "============================================================"

printf 'Passed: %s\n' "$passed"
printf 'Failed: %s\n' "$failed"

if [[ "$failed" -ne 0 ]]; then
    printf 'RESULT: Static validation FAILED\n' >&2
    exit 1
fi

printf 'RESULT: Static validation PASSED\n'
