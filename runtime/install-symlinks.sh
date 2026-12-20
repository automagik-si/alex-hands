#!/usr/bin/env bash
# Safely link ~/.local/bin/{alex-hands,alex-desktop-mcp} to this repo's versioned runtime/ scripts.
# Does NOT restart running services or kill active user processes.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: runtime/install-symlinks.sh [--dry-run] [--bin-dir DIR]

Safely links:
  <BIN_DIR>/alex-hands        -> <repo>/runtime/alex-hands
  <BIN_DIR>/alex-desktop-mcp  -> <repo>/runtime/alex-desktop-mcp

Existing non-matching files or symlinks are backed up to <target>.bak.<timestamp>
before linking. Running services are never restarted.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --bin-dir)
      if [[ $# -lt 2 ]]; then
        echo "Error: --bin-dir requires a path argument" >&2
        exit 2
      fi
      BIN_DIR="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

link_one() {
  local name="$1"
  local src="${SCRIPT_DIR}/${name}"
  local dst="${BIN_DIR}/${name}"

  if [[ ! -f "$src" ]]; then
    echo "Error: missing source file: $src" >&2
    exit 1
  fi
  if [[ ! -x "$src" ]]; then
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo "[dry-run] chmod +x $src"
    else
      chmod +x "$src"
    fi
  fi

  if [[ -L "$dst" ]]; then
    local cur_target
    cur_target="$(readlink -f "$dst" 2>/dev/null || true)"
    local src_real
    src_real="$(readlink -f "$src")"
    if [[ "$cur_target" == "$src_real" ]]; then
      echo "[ok] $dst -> $src (already linked)"
      return 0
    fi
  fi

  if [[ -e "$dst" || -L "$dst" ]]; then
    local ts
    ts="$(date +%Y%m%d%H%M%S)"
    local backup="${dst}.bak.${ts}"
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo "[dry-run] backup $dst -> $backup"
    else
      mv "$dst" "$backup"
      echo "[backup] $dst -> $backup"
    fi
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] ln -s $src $dst"
  else
    mkdir -p "$BIN_DIR"
    ln -sfn "$src" "$dst"
    echo "[linked] $dst -> $src"
  fi
}

link_one "alex-hands"
link_one "alex-desktop-mcp"
