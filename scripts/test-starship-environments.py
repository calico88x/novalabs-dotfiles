#!/usr/bin/env python3
"""Validate NovaLabs Starship rendering and environment indicators.

Requires Python 3.11+, ChezMoi, and the catalog-pinned Starship version.
Uses temporary configuration files and isolated subprocess environments.
Does not install applications or modify managed host configuration.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

TEMPLATE = ROOT / "private_dot_config/starship.toml.tmpl"

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

SCENARIOS = (
    ("inactive", {}, ""),
    ("empty", {
        "VIRTUAL_ENV": "",
        "CONDA_DEFAULT_ENV": "",
    }, ""),
    ("conda-base", {
        "CONDA_DEFAULT_ENV": "base",
    }, "\ue715 (base) "),
    ("conda-named", {
        "CONDA_DEFAULT_ENV": "development",
    }, "\ue715 (development) "),
    ("conda-prefix", {
        "CONDA_DEFAULT_ENV": "/opt/envs/development",
    }, "\ue715 (development) "),
    ("venv", {
        "VIRTUAL_ENV": "/workspace/.venv",
    }, "\ue235 (.venv) "),
    ("nested", {
        "CONDA_DEFAULT_ENV": "base",
        "VIRTUAL_ENV": "/workspace/.venv",
    }, "\ue235 (.venv) "),
    ("venv-deactivated", {
        "CONDA_DEFAULT_ENV": "base",
    }, "\ue715 (base) "),
    ("spaces", {
        "VIRTUAL_ENV": "/workspace/my environment",
    }, "\ue235 (my environment) "),
)


STATUS_CODES = (0, 1, 42, 126, 127, 130, 0)


def require(condition, message):
    """Fail explicitly, including under Python optimization."""
    if not condition:
        raise AssertionError(message)


def load_toml(path):
    with (ROOT / path).open("rb") as file:
        return tomllib.load(file)


def render(profile, with_docker=False):
    """Render through the actual ChezMoi profile selector."""
    result = subprocess.run(
        [
            "chezmoi",
            "--source", str(ROOT),
            "--override-data", json.dumps({
                "profile": profile,
                "withDocker": with_docker,
            }),
            "execute-template",
            "--file", str(TEMPLATE),
        ],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )
    return result.stdout


def check_version(apps):
    expected = apps["starship"]["version"]

    result = subprocess.run(
        ["starship", "--version"],
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )

    actual = result.stdout.splitlines()[0].split()[1]

    require(
        actual == expected,
        f"Starship version mismatch: {actual} != {expected}",
    )

    print(f"PASS: Starship version {actual}")


def check_configuration(profile, rendered, theme):
    require(
        "{{" not in rendered,
        f"{profile}: unresolved template directive",
    )

    config = tomllib.loads(rendered)
    prompt = config["format"]

    require(
        prompt.count("${custom.python_env}") == 1,
        f"{profile}: duplicate environment module",
    )

    require(
        "$line_break${custom.python_env}"
        "${custom.user_marker}${custom.root_marker}$character"
        in prompt,
        f"{profile}: incorrect environment placement",
    )

    require(
        "$conda" not in prompt and "conda" not in config,
        f"{profile}: obsolete Conda module",
    )

    require(
        "$python" in prompt.split("$line_break")[0],
        f"{profile}: missing Python runtime segment",
    )

    require(
        "$virtualenv" not in config["python"]["format"],
        f"{profile}: duplicate virtual environment display",
    )

    require(
        config["palette"] in config["palettes"],
        f"{profile}: invalid host palette",
    )

    require(
        set(config["character"]) == {
            "success_symbol",
            "error_symbol",
            "vimcmd_symbol",
            "vimcmd_replace_one_symbol",
            "vimcmd_replace_symbol",
            "vimcmd_visual_symbol",
        },
        f"{profile}: incomplete character configuration",
    )

    require(
        {"user_marker", "root_marker", "python_env"}
        <= set(config["custom"]),
        f"{profile}: incomplete custom modules",
    )

    require(
        prompt.count("$status") == 1
        and "$status$line_break" in prompt,
        f"{profile}: incorrect exit status placement",
    )

    status = config["status"]

    require(
        status["disabled"] is False
        and status["success_symbol"] == ""
        and status["format"] == "[ Exit Code: $status]($style)"
        and status["style"] == "bold fg:error"
        and status["map_symbol"] is False
        and status["pipestatus"] is False,
        f"{profile}: incorrect exit status configuration",
    )

    module = config["custom"]["python_env"]

    require(
        module["style"] == "fg:" + theme["shared"]["environment"],
        f"{profile}: environment color mismatch",
    )

    require(
        module["shell"] == ["sh"],
        f"{profile}: unexpected module shell",
    )

    require(
        module["format"] == "[$output]($style) ",
        f"{profile}: incorrect module format",
    )


def check_runtime(profile, config_path, home):
    """Exercise the actual Starship custom module."""

    base_env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TERM": "xterm-256color",
        "STARSHIP_CONFIG": str(config_path),
        "STARSHIP_CACHE": str(home / "cache"),
    }

    for name, variables, expected in SCENARIOS:
        env = {**base_env, **variables}

        result = subprocess.run(
            ["starship", "module", "custom.python_env"],
            env=env,
            cwd=home,
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=10,
        )

        actual = ANSI.sub("", result.stdout)

        require(
            actual == expected,
            f"{profile}/{name}: {actual!r} != {expected!r}",
        )

        if expected:
            require(
                "\x1b[38;2;0;255;135m" in result.stdout,
                f"{profile}/{name}: missing environment RGB color",
            )

        require(
            not result.stderr.strip(),
            f"{profile}/{name}: {result.stderr.strip()}",
        )

    for code in STATUS_CODES:
        result = subprocess.run(
            ["starship", "prompt", f"--status={code}"],
            env={**base_env, "STARSHIP_SHELL": "bash"},
            cwd=home,
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=10,
        )

        plain = ANSI.sub("", result.stdout)
        # Normalize nonprinting Bash prompt delimiters.
        plain = plain.replace(r"\[", "").replace(r"\]", "")
        plain = plain.replace("\x01", "").replace("\x02", "")
        lines = plain.splitlines()

        require(
            len(lines) == 2,
            f"{profile}/{code}: expected two prompt lines: {plain!r}",
        )

        expected = f" Exit Code: {code}" if code else ""

        require(
            lines[0].endswith("\ue0b0" + expected),
            f"{profile}/{code}: incorrect first-line ending: {lines[0]!r}; expected suffix={expected!r}; raw={result.stdout!r}",
        )

        require(
            plain.count("Exit Code:") == (1 if code else 0),
            f"{profile}/{code}: incorrect exit indicator count",
        )

        require(
            lines[1].rstrip().endswith("\u276f"),
            f"{profile}/{code}: missing command chevron",
        )

        if code:
            require(
                "38;2;255;85;85" in result.stdout.splitlines()[0],
                f"{profile}/{code}: missing exit indicator color",
            )

    print(
        f"PASS: {profile}: {len(SCENARIOS)} environment scenarios, "
        f"{len(STATUS_CODES)} exit status scenarios"
    )


def main():
    theme = load_toml(".chezmoidata/theme.toml")["theme"]
    apps = load_toml(".chezmoidata/apps.toml")["apps"]
    hosts = load_toml(".chezmoidata/hosts.toml")["hosts"]

    require(
        theme["shared"]["environment"] == "#00FF87",
        "Unexpected shared environment color",
    )

    check_version(apps)

    profiles = 0
    runtime_checks = 0

    with tempfile.TemporaryDirectory(
        prefix="novalabs-starship-"
    ) as temporary:
        workspace = Path(temporary)
        home = workspace / "home"
        home.mkdir()

        for profile in sorted(hosts):
            rendered = render(profile)

            require(
                rendered == render(profile),
                f"{profile}: non-deterministic rendering",
            )

            check_configuration(profile, rendered, theme)

            config_path = workspace / f"{profile}.toml"
            config_path.write_text(rendered, encoding="utf-8")

            check_runtime(profile, config_path, home)

            if profile == "ubuntulab":
                require(
                    render(profile, with_docker=True) == rendered,
                    "UbuntuLab: Docker option changed Starship theme",
                )

            profiles += 1
            runtime_checks += len(SCENARIOS) + len(STATUS_CODES)

    print(f"PASS: {profiles} Starship profiles validated")
    print(f"PASS: {runtime_checks} runtime scenarios validated")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        print(
            f"FAIL: Command failed\n{error.stderr}",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
