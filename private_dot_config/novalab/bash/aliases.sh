# shellcheck shell=bash

# Compatibility aliases for distributions that rename executables.
if command -v batcat >/dev/null 2>&1 &&
  ! command -v bat >/dev/null 2>&1
then
  alias bat='batcat'
fi

if command -v fdfind >/dev/null 2>&1 &&
  ! command -v fd >/dev/null 2>&1
then
  alias fd='fdfind'
fi



# Short names for the shared terminal interfaces.
if command -v lazygit >/dev/null 2>&1; then
  alias lzg='lazygit'
fi

if command -v lazydocker >/dev/null 2>&1; then
  alias lzd='lazydocker'
fi

# LSD for LL
if command -v lsd >/dev/null 2>&1; then
  alias ll='lsd -lahF --group-dirs=first'
fi

# LSD for LS
if command -v lsd >/dev/null 2>&1; then
  alias ls='lsd'
fi

# Kubecolor for kubectl
if command -v kubecolor >/dev/null 2>&1; then
  alias kga='kubecolor get all --all-namespaces'
  alias kgp='kubecolor get pods --all-namespaces -o wide'
fi

# Hermes authenticated dashboard (ZGX profile).
if [[ "${NOVALAB_HOST_PROFILE:-}" == "zgx" ]] &&
  command -v hermes >/dev/null 2>&1
then
  alias hermes-dash='HERMES_DASHBOARD_PUBLIC_URL=https://hermes.caliconet.lab hermes dashboard --host 127.0.0.1 --port 9119 --no-open'
fi
