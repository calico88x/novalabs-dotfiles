#!/usr/bin/env python3
"""Exercise real Zoxide and Starship integration in isolated Bash PTYs."""

import fcntl
import os
import pty
import re
import select
import shlex
import signal
import struct
import subprocess
import tempfile
import termios
import time
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASH_DIR = ROOT / "private_dot_config/novalab/bash"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
READY = "NOVALABS_READY>"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_versions():
    apps = tomllib.loads(
        (ROOT / ".chezmoidata/apps.toml").read_text(encoding="utf-8")
    )["apps"]

    for name in ("starship", "zoxide"):
        result = subprocess.run(
            [name, "--version"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )

        version = result.stdout.splitlines()[0].split()[1]

        require(
            version == apps[name]["version"],
            f"{name}: unexpected version {version}",
        )

        print(f"PASS: pinned {name} {version}")


class InteractiveShell:
    def __init__(self, rcfile, env, cwd):
        self.pid, self.fd = pty.fork()

        if self.pid == 0:
            os.chdir(cwd)
            os.execvpe(
                "bash",
                ["bash", "--noprofile", "--rcfile", str(rcfile), "-i"],
                env,
            )

        fcntl.ioctl(
            self.fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", 40, 200, 0, 0),
        )

    def prompt(self, timeout=15):
        output = bytearray()
        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            remaining = max(0, deadline - time.monotonic())
            readable, _, _ = select.select([self.fd], [], [], remaining)

            if not readable:
                break

            try:
                chunk = os.read(self.fd, 65536)
            except OSError as error:
                raise AssertionError(
                    f"Shell closed before prompt: {bytes(output)!r}"
                ) from error

            if not chunk:
                break

            output.extend(chunk)
            plain = ANSI.sub("", output.decode("utf-8", errors="replace"))

            if READY in plain:
                return plain

        raise AssertionError(f"Prompt timeout: {bytes(output)!r}")

    def command(self, command):
        os.write(self.fd, (command + "\n").encode("utf-8"))
        return self.prompt()

    def close(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        finally:
            os.close(self.fd)
            os.waitpid(self.pid, 0)


def check_status(shell, command, code):
    output = shell.command(command)
    prompt = output[:output.rindex(READY)].splitlines()[-1]

    expected = f"Exit Code: {code}" if code else ""

    require(
        ("Exit Code:" in prompt) == bool(code),
        f"{command}: incorrect status presence: {output!r}",
    )

    if code:
        require(
            expected in prompt and "ERR" in prompt,
            f"{command}: incorrect error prompt: {output!r}",
        )
    else:
        require(
            "OK" in prompt,
            f"{command}: missing success prompt: {output!r}",
        )

    print(f"PASS: prompt status {code}: {command}")


def make_executable(path, content):
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def test_shell(workspace):
    home = workspace / "home"
    home.mkdir()

    mock_bin = workspace / "bin"
    mock_bin.mkdir()

    no_delta = workspace / "no-delta"
    no_delta.mkdir()

    project = workspace / "novalabs-integration-project"
    project.mkdir()

    make_executable(
        mock_bin / "git",
        '#!/bin/sh\nprintf "GIT:%s\\n" "$@"\n',
    )

    make_executable(
        mock_bin / "delta",
        "#!/bin/sh\nexit 0\n",
    )

    (no_delta / "git").symlink_to(mock_bin / "git")

    # Narrow prompt fixture: use the production shared status module
    # while making success and failure symbols machine distinguishable.
    config = workspace / "starship.toml"

    status = (
        ROOT / ".chezmoitemplates/starship/shared/status.toml.tmpl"
    ).read_text(encoding="utf-8")

    config.write_text(
        'format = "$status$character NOVALABS_READY> "\n'
        'add_newline = false\n'
        'palette = "integration"\n\n'
        '[palettes.integration]\n'
        'error = "#FF5555"\n\n'
        '[character]\n'
        'success_symbol = "[OK](green)"\n'
        'error_symbol = "[ERR](red)"\n\n'
        + status,
        encoding="utf-8",
    )

    rcfile = home / ".bashrc"

    rcfile.write_text(
        f"source {shlex.quote(str(BASH_DIR / 'init.sh'))}\n",
        encoding="utf-8",
    )

    env = {
        "HOME": str(home),
        "PATH": str(mock_bin) + ":" + os.environ["PATH"],
        "LANG": "C.UTF-8",
        "TERM": "xterm-256color",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "STARSHIP_CONFIG": str(config),
        "STARSHIP_CACHE": str(workspace / "starship-cache"),
        "_ZO_DATA_DIR": str(workspace / "zoxide-data"),
    }

    shell = InteractiveShell(rcfile, env, home)

    try:
        shell.prompt()

        check_status(shell, "true", 0)
        check_status(shell, "false", 1)
        check_status(shell, "(exit 42)", 42)
        check_status(shell, "(exit 127)", 127)
        check_status(shell, "true", 0)

        check_status(
            shell,
            '[[ "$(type -t cd)" == builtin ]]',
            0,
        )

        check_status(shell, "declare -F z zi >/dev/null", 0)

        check_status(
            shell,
            "cd " + shlex.quote(str(project)),
            0,
        )

        check_status(shell, "cd", 0)
        check_status(shell, "z novalabs-integration-project", 0)

        check_status(
            shell,
            '[[ "$PWD" == ' + shlex.quote(str(project)) + " ]]",
            0,
        )

        print("PASS: native cd and Zoxide navigation")

        snapshot = (
            'declare -p PROMPT_COMMAND STARSHIP_PROMPT_COMMAND '
            '2>/dev/null || :'
        )

        before_hooks = shell.command(
            snapshot + "; trap -p DEBUG"
        )

        check_status(shell, f'before="$({snapshot})"', 0)
        check_status(shell, "reload_shell", 0)

        after_hooks = shell.command(
            snapshot + "; trap -p DEBUG"
        )

        output = shell.command(
            f'[[ "$before" == "$({snapshot})" ]]'
            " && printf '%s\\n' HOOKS_MATCH"
        )

        # Do not rely on the prompt's status indicator to establish
        # hook equality: status reporting is itself under test.
        require(
            "HOOKS_MATCH" in output.splitlines(),
            f"Prompt hooks changed during reload:\n"
            f"Before: {before_hooks!r}\n"
            f"After: {after_hooks!r}\n"
            f"Comparison: {output!r}",
        )

        check_status(shell, "(exit 42)", 42)
        check_status(shell, "true", 0)

        # Ensure that guarding the history hook did not disable it.
        history_command = "printf '%s\\n' novalabs-history-probe"

        check_status(shell, history_command, 0)

        history_file = home / ".bash_history"

        require(
            history_file.is_file()
            and history_command in history_file.read_text(
                encoding="utf-8"
            ).splitlines(),
            "History synchronization stopped after shell reload",
        )

        print("PASS: repeated shell initialization")
        print("PASS: history synchronization preserved")

        output = shell.command("gdiff --cached")

        require(
            all(
                token in output
                for token in (
                    "GIT:-c",
                    "GIT:core.pager=delta",
                    "GIT:diff",
                    "GIT:--cached",
                )
            ),
            f"Interactive Delta selection failed: {output!r}",
        )

        output = shell.command(
            "PATH=" + shlex.quote(str(no_delta)) + " gdiff --cached"
        )

        require(
            "GIT:diff" in output
            and "GIT:--cached" in output
            and "GIT:core.pager=delta" not in output,
            f"Native Git fallback failed: {output!r}",
        )

        print("PASS: interactive Git pager selection and fallback")

    finally:
        shell.close()

    # A non-TTY consumer must retain native Git output.
    result = subprocess.run(
        [
            "bash",
            "--noprofile",
            "--norc",
            "-c",
            'source "$1"; gdiff --cached',
            "test",
            str(BASH_DIR / "functions.sh"),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )

    require(
        result.stdout.splitlines() == ["GIT:diff", "GIT:--cached"],
        f"Noninteractive Git output changed: {result.stdout!r}",
    )

    print("PASS: noninteractive Git output preserved")

    # Simulate failed Zoxide discovery without hiding other tools.
    rcfile.write_text(
        'command() {\n'
        '  if [[ "$*" == "-v zoxide" ]]; then return 1; fi\n'
        '  builtin command "$@"\n'
        '}\n'
        f"source {shlex.quote(str(BASH_DIR / 'init.sh'))}\n",
        encoding="utf-8",
    )

    shell = InteractiveShell(rcfile, env, home)

    try:
        shell.prompt()

        check_status(
            shell,
            "! declare -F z zi >/dev/null",
            0,
        )

        check_status(shell, "(exit 42)", 42)
        check_status(shell, "true", 0)

        print("PASS: unavailable Zoxide does not affect the prompt")

    finally:
        shell.close()


def main():
    check_versions()

    with tempfile.TemporaryDirectory(prefix="novalabs-cli-shell-") as temp:
        test_shell(Path(temp))

    print("PASS: CLI shell integration regression")


if __name__ == "__main__":
    main()
