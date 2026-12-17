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

# Restore native ls behavior.
unalias ls 2>/dev/null || true

# Enhanced directory listings using lsd.
if command -v lsd >/dev/null 2>&1; then
  # Detailed listing with hidden files and directories first.
  alias ll='lsd -lahF --group-dirs=first'

  # Detailed listing with calculated directory sizes.
  # Suppress filesystem traversal diagnostics.
  alias lh='lsd -lahF --group-dirs=first --total-size 2>/dev/null'

  # Detailed tree view, limited to two levels of display.
  # Include calculated directory sizes and suppress diagnostics.
  alias lh2='lsd -lahF --group-dirs=first --total-size --tree --depth 2 2>/dev/null'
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
