# shellcheck shell=bash

# This file must be sourced by an interactive Bash shell.
if [[ $- != *i* ]]; then
  return 0
fi

_novalab_bash_dir="$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 &&
    pwd -P
)" || return 1

# Environment first: establishes XDG paths and ~/.local/bin.
if [[ -r "${_novalab_bash_dir}/env.sh" ]]; then
  # shellcheck disable=SC1090
  source "${_novalab_bash_dir}/env.sh"
fi

# Shell behavior and helpers do not depend on Mise.
for _novalab_file in \
  options.sh \
  functions.sh
do
  if [[ -r "${_novalab_bash_dir}/${_novalab_file}" ]]; then
    # shellcheck disable=SC1090
    source "${_novalab_bash_dir}/${_novalab_file}"
  fi
done

# Activate the Mise-managed toolchain before resolving command aliases.
# Starship captures existing prompt hooks during initialization.
# Repeated Mise activation would register a second prompt hook outside
# Starship's captured lifecycle.
if [[ "${_novalab_mise_initialized:-0}" != 1 ]]; then
  _novalab_mise_command=""

  if command -v mise >/dev/null 2>&1; then
    _novalab_mise_command=mise
  elif [[ -x "${HOME}/.local/bin/mise" ]]; then
    _novalab_mise_command="${HOME}/.local/bin/mise"
  fi

  if [[ -n "${_novalab_mise_command}" ]]; then
    if _novalab_mise_init="$("${_novalab_mise_command}" activate bash)" &&
      [[ -n "${_novalab_mise_init}" ]] &&
      eval "${_novalab_mise_init}"
    then
      _novalab_mise_initialized=1
    fi
  fi

  unset _novalab_mise_command
  unset _novalab_mise_init
fi

# Expose the canonical NovaLabs host profile to the interactive environment.
_novalab_host_file="${XDG_CONFIG_HOME}/novalab/host"

if [[ -r "${_novalab_host_file}" ]]; then
  IFS= read -r NOVALAB_HOST_PROFILE < "${_novalab_host_file}"
fi

if [[ -z "${NOVALAB_HOST_PROFILE:-}" ]]; then
  NOVALAB_HOST_PROFILE="$(
    (hostname -s 2>/dev/null || hostname) |
      tr '[:upper:]' '[:lower:]'
  )"
fi

export NOVALAB_HOST_PROFILE

if [[ -r "${_novalab_bash_dir}/aliases.sh" ]]; then
  # shellcheck disable=SC1090
  source "${_novalab_bash_dir}/aliases.sh"
fi

# Initialize directory navigation before Starship captures prompt hooks.
# Preserve native cd and avoid duplicate initialization on shell reload.
if command -v zoxide >/dev/null 2>&1 &&
  ! declare -F __zoxide_hook >/dev/null 2>&1
then
  if _novalab_zoxide_init="$(zoxide init bash --cmd z)"; then
    eval "${_novalab_zoxide_init}"
  fi

  unset _novalab_zoxide_init
fi

# Starship is provided by Mise on managed hosts.
if command -v starship >/dev/null 2>&1; then
  # Let Starship manage Python virtual environment indicators.
  export VIRTUAL_ENV_DISABLE_PROMPT=1

  # Initialize prompt hooks once per interactive shell.
  # Reinitialization can disrupt command status tracking.
  if [[ "${_novalab_starship_initialized:-0}" != 1 ]]; then
    if _novalab_starship_init="$(starship init bash)"; then
      if eval "${_novalab_starship_init}"; then
        _novalab_starship_initialized=1
      fi
    fi

    unset _novalab_starship_init
  fi
fi

unset _novalab_bash_dir
unset _novalab_file
unset _novalab_host_file
