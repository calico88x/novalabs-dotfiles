#!/usr/bin/env python3
"""Evaluate read-only fleet observations against local NovaLabs policy."""

import argparse
import base64
import csv
import json
import sys
import tomllib
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]

EXECUTABLE_OVERRIDES = {
    "rust": "rustc",
    "ripgrep": "rg",
    "neovim": "nvim",
    "tree-sitter-cli": "tree-sitter",
    "superfile": "spf",
    "network-doctor": "netdoc",
    "tealdeer": "tldr",
}

# Mise can report core backend identifiers without their prefix.
# Keep mappings explicit and validated against observed native output.
INVENTORY_BACKEND_ALIASES = {
    "core:node": "node",
}

ARCHITECTURES = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "aarch64": "arm64",
    "arm64": "arm64",
}

DEBIAN_IDS = {"debian", "ubuntu", "raspbian"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_policy():
    with (ROOT / ".chezmoidata/apps.toml").open("rb") as handle:
        apps = tomllib.load(handle)["apps"]

    with (ROOT / ".chezmoidata/hosts.toml").open("rb") as handle:
        hosts = tomllib.load(handle)["hosts"]

    with (ROOT / "scripts/native-packages.tsv").open(
        encoding="utf-8", newline=""
    ) as handle:
        native = list(csv.DictReader(handle, delimiter="\t"))

    packages = [row["package"] for row in native]

    require(
        len(packages) == len(set(packages)),
        "Duplicate native package declarations",
    )

    require(
        all(
            row["scope"] in {"common", "any", "named", "deferred"}
            for row in native
        ),
        "Invalid native catalog scope",
    )

    return apps, hosts, native


def executable(name):
    return EXECUTABLE_OVERRIDES.get(name, name)


def expected_apps(apps, host, profile, with_docker):
    if host["kernel"] != "linux" or host["mutation"] != "managed":
        return {}

    expected = {}

    for name, app in apps.items():
        if profile in app.get("exclude_profiles", []):
            continue

        profiles = app["profiles"]

        enabled = (
            "all-linux" in profiles or profile in profiles
        )

        flag = app.get("optional_profiles", {}).get(profile)

        if flag:
            require(
                flag == "withDocker",
                f"Unsupported enrollment flag: {flag}",
            )

            enabled = enabled or with_docker

        if enabled:
            expected[name] = app

    return expected


def expected_native(native, profile):
    scopes = {"common", "any" if profile == "any" else "named"}

    return {
        row["package"]
        for row in native
        if row["scope"] in scopes
    }


def records(lines, name, width):
    result = []

    for line in lines:
        if line.startswith(name + "\t"):
            fields = line.split("\t")

            require(
                len(fields) == width,
                f"Malformed {name} record",
            )

            result.append(fields[1:])

    return result


def single(lines, name, width):
    result = records(lines, name, width)

    require(
        len(result) == 1,
        f"Expected exactly one {name} record",
    )

    return result[0]


def inventory_backend(backend, inventory):
    alias = INVENTORY_BACKEND_ALIASES.get(backend)

    candidates = [
        key for key in (backend, alias)
        if key is not None and key in inventory
    ]

    require(
        len(candidates) <= 1,
        f"Ambiguous Mise backend identity: {backend}",
    )

    return candidates[0] if candidates else backend


def contained_path(path, directory):
    candidate = PurePosixPath(path)
    root = PurePosixPath(directory)

    return (
        candidate.is_absolute()
        and root.is_absolute()
        and ".." not in candidate.parts
        and ".." not in root.parts
        and candidate.is_relative_to(root)
        and candidate != root
    )


def evaluate(lines, target, policy):
    apps, hosts, native = policy

    hostname, architecture, distribution = single(lines, "HOST", 4)
    profile, = single(lines, "PROFILE", 2)
    kernel, distro_id, cargo_home = single(lines, "PLATFORM", 4)
    docker_flag, = single(lines, "DOCKER", 2)

    require(profile in hosts, f"Unknown enrolled profile: {profile}")

    require(
        kernel.lower() == "linux" and distro_id in DEBIAN_IDS,
        "Compliance auditing currently requires Debian-family Linux",
    )

    host = hosts[profile]

    require(
        host["mutation"] == "managed" and host["kernel"] == "linux",
        "Profile is outside managed Linux compliance scope",
    )

    require(
        docker_flag in {"true", "false"},
        "Optional Docker enrollment could not be established",
    )

    identity_issues = []

    # Validate explicit default fleet alias relationships.
    expected_profile = (
        "any" if target == "ops-lab"
        else target if target in hosts
        else None
    )

    if expected_profile is not None and profile != expected_profile:
        identity_issues.append(
            f"Expected profile {expected_profile}; found {profile}"
        )

    short_hostname = hostname.split(".", 1)[0].lower()

    if host["hostnames"] and short_hostname not in {
        value.lower() for value in host["hostnames"]
    }:
        identity_issues.append(f"Unexpected hostname: {hostname}")

    if host["expected_ids"] and distro_id not in host["expected_ids"]:
        identity_issues.append(f"Unexpected distribution ID: {distro_id}")

    if ARCHITECTURES.get(architecture) not in host["expected_architectures"]:
        identity_issues.append(f"Unexpected architecture: {architecture}")

    # Native package requirements.
    package_rows = records(lines, "PACKAGE", 4)

    observed = {
        package: installed
        for package, installed, candidate in package_rows
    }

    require(
        len(observed) == len(package_rows),
        "Duplicate package observations",
    )

    require(
        set(observed) == {row["package"] for row in native},
        "Compliance requires the complete native inventory",
    )

    required_native = expected_native(native, profile)

    missing_native = sorted(
        package for package in required_native
        if observed[package] == "-"
    )

    # Mise inventory is transmitted as base64-encoded JSON.
    mise_state, payload = single(lines, "MISE", 3)

    if mise_state == "missing":
        inventory = {}
    elif mise_state == "ok":
        inventory = json.loads(
            base64.b64decode(payload, validate=True).decode("utf-8")
        )
    else:
        raise ValueError("Mise inventory could not be collected")

    require(
        isinstance(inventory, dict)
        and all(isinstance(value, list) for value in inventory.values()),
        "Unexpected Mise inventory structure",
    )

    resolution_rows = records(lines, "RESOLVE", 3)

    resolutions = dict(resolution_rows)

    require(
        len(resolutions) == len(resolution_rows),
        "Duplicate executable observations",
    )

    require(
        set(resolutions) == {executable(name) for name in apps},
        "Incomplete executable resolution inventory",
    )

    required_apps = expected_apps(
        apps, host, profile, docker_flag == "true"
    )

    application_rows = []

    for name, app in sorted(required_apps.items()):
        backend = app["backend"]
        pin = app["version"]
        observed_backend = inventory_backend(backend, inventory)
        entries = inventory.get(observed_backend, [])
        resolved = resolutions[executable(name)]

        exact = [
            entry for entry in entries
            if entry.get("installed") is True
            and entry.get("active") is True
            and entry.get("version") == pin
            and entry.get("requested_version") == pin
        ]

        actual = ", ".join(
            sorted({
                str(entry.get("version", "-"))
                for entry in entries
            })
        ) or "-"

        if not entries:
            status = "Missing"
        elif not exact:
            status = "VersionOrActivationDrift"
        elif resolved == "-":
            status = "Unresolved"
        elif len(exact) != 1:
            status = "AmbiguousInstallation"
        else:
            install_path = exact[0].get("install_path", "")

            valid_path = (
                bool(install_path)
                and contained_path(resolved, install_path)
            )

            if name == "rust":
                # Rustup intentionally exposes a shim outside Mise.
                valid_path = valid_path or (
                    PurePosixPath(cargo_home).is_absolute()
                    and resolved == str(
                        PurePosixPath(cargo_home) / "bin/rustc"
                    )
                )

            status = "Compliant" if valid_path else "UnexpectedExecutable"

        application_rows.append({
            "Application": name,
            "Backend": backend,
            "InventoryBackend": observed_backend,
            "Expected": pin,
            "Actual": actual,
            "Executable": executable(name),
            "ResolvedPath": resolved,
            "Status": status,
        })

    mise_issues = [
        row for row in application_rows
        if row["Status"] != "Compliant"
    ]

    expected_backends = {
        inventory_backend(app["backend"], inventory)
        for app in required_apps.values()
    }

    extra_mise = sorted(set(inventory) - expected_backends)

    preserved = [
        name for name in host.get("preserve_present_tools", [])
        if name not in required_apps
    ]

    compliant = not identity_issues and not missing_native and not mise_issues

    return {
        "Verdict": "Compliant" if compliant else "Noncompliant",
        "Profile": profile,
        "Hostname": hostname,
        "Architecture": architecture,
        "Distribution": distribution,
        "WithDocker": docker_flag == "true",
        "IdentityIssues": identity_issues,
        "NativeRequired": len(required_native),
        "NativeMissing": missing_native,
        "MiseRequired": len(required_apps),
        "MiseCompliant": len(required_apps) - len(mise_issues),
        "MiseIssues": mise_issues,
        "MiseApplications": application_rows,
        "ExtraMise": extra_mise,
        "PreservedExceptions": preserved,
    }


def self_test(policy):
    apps, hosts, native = policy

    def fixture(
        profile="any",
        *,
        missing_native=None,
        missing_app=None,
        wrong_version=None,
        wrong_path=None,
        with_docker=False,
    ):
        host = hosts[profile]
        hostname = host["hostnames"][0] if host["hostnames"] else "ops-lab"
        arch = host["expected_architectures"][0]
        distro = host["expected_ids"][0] if host["expected_ids"] else "ubuntu"

        lines = [
            f"HOST\t{hostname}\t{arch}\tTest Linux",
            f"PROFILE\t{profile}",
            f"PLATFORM\tLinux\t{distro}\t/home/test/.cargo",
            f"DOCKER\t{str(with_docker).lower()}",
        ]

        required = expected_native(native, profile)

        for row in native:
            name = row["package"]

            installed = (
                "1.0" if name in required and name != missing_native
                else "-"
            )

            lines.append(f"PACKAGE\t{name}\t{installed}\t2.0")

        inventory = {}
        paths = {}

        for name, app in expected_apps(
            apps, host, profile, with_docker
        ).items():
            if name == missing_app:
                continue

            pin = app["version"]
            directory = f"/tmp/test-installs/{name}/{pin}"

            observed_backend = (
                "node" if name == "node" else app["backend"]
            )

            inventory[observed_backend] = [{
                "version": "0.0.0" if name == wrong_version else pin,
                "requested_version": pin,
                "installed": True,
                "active": True,
                "install_path": directory,
            }]

            paths[executable(name)] = (
                "/usr/bin/foreign"
                if name == wrong_path
                else "/home/test/.cargo/bin/rustc"
                if name == "rust"
                else f"{directory}/bin/{executable(name)}"
            )

        # Extra applications are informational.
        inventory["github:example/local-tool"] = []

        payload = base64.b64encode(
            json.dumps(inventory).encode("utf-8")
        ).decode("ascii")

        lines.append(f"MISE\tok\t{payload}")

        for name in apps:
            command = executable(name)
            lines.append(
                f"RESOLVE\t{command}\t{paths.get(command, '-')}"
            )

        return lines

    def check(condition, message):
        require(condition, message)
        print(f"PASS: {message}")

    report = evaluate(fixture(), "ops-lab", policy)

    check(
        report["Verdict"] == "Compliant",
        "Complete any profile",
    )

    check(
        "github:example/local-tool" in report["ExtraMise"],
        "Extra applications are informational",
    )

    node = next(
        row for row in report["MiseApplications"]
        if row["Application"] == "node"
    )

    check(
        node["Backend"] == "core:node"
        and node["InventoryBackend"] == "node"
        and node["Status"] == "Compliant"
        and "node" not in report["ExtraMise"],
        "Core Node backend identity normalization",
    )

    try:
        inventory_backend("core:node", {"core:node": [], "node": []})
    except ValueError:
        print("PASS: Ambiguous Node backend identity rejected")
    else:
        raise ValueError("Ambiguous backend identity accepted")

    check(
        evaluate(
            fixture(missing_native="jq"), "ops-lab", policy
        )["NativeMissing"] == ["jq"],
        "Missing native requirement detected",
    )

    check(
        evaluate(
            fixture(missing_app="yq"), "ops-lab", policy
        )["MiseIssues"][0]["Status"] == "Missing",
        "Missing Mise application detected",
    )

    check(
        evaluate(
            fixture(wrong_version="delta"), "ops-lab", policy
        )["MiseIssues"][0]["Status"] == "VersionOrActivationDrift",
        "Incorrect version detected",
    )

    check(
        evaluate(
            fixture(wrong_path="zoxide"), "ops-lab", policy
        )["MiseIssues"][0]["Status"] == "UnexpectedExecutable",
        "Unexpected executable detected",
    )

    report = evaluate(fixture("zgx"), "zgx", policy)

    check(
        report["Verdict"] == "Compliant"
        and report["PreservedExceptions"] == ["btop"],
        "ZGX external btop exception preserved",
    )

    check(
        not {"just", "hyperfine"} & {
            row["Application"] for row in report["MiseApplications"]
        },
        "Engineering-only tools excluded from named profiles",
    )

    without = evaluate(fixture("ubuntulab"), "ubuntulab", policy)
    with_docker = evaluate(
        fixture("ubuntulab", with_docker=True), "ubuntulab", policy
    )

    check(
        {
            row["Application"] for row in with_docker["MiseApplications"]
        } - {
            row["Application"] for row in without["MiseApplications"]
        } == {"lazydocker"},
        "UbuntuLab optional Docker enrollment",
    )

    check(
        evaluate(fixture(), "zgx", policy)["IdentityIssues"],
        "Unexpected enrolled profile detected",
    )

    check(
        not expected_apps(apps, hosts["opnsense"], "opnsense", False),
        "OPNsense application exclusion",
    )

    print("PASS: Fleet compliance policy regression")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target")
    parser.add_argument("--executables", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    policy = load_policy()

    if args.executables:
        names = sorted({executable(name) for name in policy[0]})
        print("\n".join(names))
    elif args.self_test:
        self_test(policy)
    else:
        require(bool(args.target), "Missing audit target")
        lines = json.load(sys.stdin)

        require(
            isinstance(lines, list)
            and all(isinstance(line, str) for line in lines),
            "Invalid audit observations",
        )

        print(json.dumps(evaluate(lines, args.target, policy)))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
