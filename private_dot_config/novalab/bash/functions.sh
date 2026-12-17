# shellcheck shell=bash

command_exists() {
  command -v "$1" >/dev/null 2>&1
}

mkcd() {
  if (( $# != 1 )); then
    printf 'Usage: mkcd DIRECTORY\n' >&2
    return 2
  fi

  mkdir -p -- "$1" && cd -- "$1"
}

reload_shell() {
  if [[ -r "${HOME}/.bashrc" ]]; then
    # shellcheck disable=SC1091
    source "${HOME}/.bashrc"
  else
    printf 'No readable Bash configuration found at %s\n' "${HOME}/.bashrc" >&2
    return 1
  fi
}

# Edit privileged files using the current Mise-managed Neovim.
sedit() {
  local editor

  editor="$(mise which nvim)" || return 1
  SUDO_EDITOR="$editor" sudoedit -- "$@"
}

# Execute a Mise-managed binary with elevated privileges.
sudomise() {
  if (( $# < 1 )); then
    printf 'Usage: sudomise COMMAND [ARGS...]\n' >&2
    return 2
  fi

  local executable

  executable="$(mise which "$1")" || return 1
  shift

  sudo -- "$executable" "$@"
}

# Use Delta for interactive diffs without replacing the native Git pager.
# Preserve normal output for pipes, redirections and missing Delta.
gdiff() {
  if [[ -t 1 ]] && command_exists delta; then
    command git -c core.pager=delta diff "$@"
  else
    command git diff "$@"
  fi
}
