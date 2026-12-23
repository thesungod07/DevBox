#!/usr/bin/env bash
# =============================================================================
# devbox — Portable Offline Dev & Security Tool Installer (Linux x86_64 + macOS)
#
# Usage:
#   wget -qO- https://<user>.github.io/<repo>/install.sh | bash -s -- --dev --sec
#   wget https://<user>.github.io/<repo>/install.sh && chmod +x install.sh
#   ./install.sh --list
#   ./install.sh --dev-cli --dev-nvim-config --sec-go --sec-cli
#   ./install.sh --local-dir ./dist --dev-nvim-config
#
# Installs 100% locally into $DEVBOX_HOME (default: ~/.local/devbox).
# Requires ZERO root/sudo and NEVER edits your dotfiles (~/.zshrc, ~/.bashrc).
# =============================================================================

set -euo pipefail

DEVBOX_HOME="${DEVBOX_HOME:-$HOME/.local/devbox}"
DEVBOX_REPO="${DEVBOX_REPO:-thesungod07/DevBox}"
DEVBOX_RELEASE_TAG="${DEVBOX_RELEASE_TAG:-v1.0.0}"
DEVBOX_PAGES_URL="${DEVBOX_PAGES_URL:-https://thesungod07.github.io/DevBox}"
LOCAL_DIR=""
VERIFY_SHA=1
ACTION="install"
SELECTED_BUNDLES=()

# Subdivision defaults
DEV_DEFAULT=(dev-cli dev-python dev-rust dev-cpp dev-nvim-config)
DEV_LITE=(dev-cli dev-python dev-nvim-config)
SEC_DEFAULT=(sec-go sec-cli)
SEC_FULL=(sec-go sec-cli sec-seclists sec-burp sec-metasploit)
ALL_BUNDLES=(dev-cli dev-python dev-rust dev-cpp dev-nvim-config sec-go sec-cli sec-seclists sec-burp sec-metasploit)

# Color helpers (only when stdout is a TTY)
if [ -t 1 ]; then
  C_BOLD=$'\033[1m'
  C_DIM=$'\033[2m'
  C_GREEN=$'\033[32m'
  C_YELLOW=$'\033[33m'
  C_BLUE=$'\033[34m'
  C_RED=$'\033[31m'
  C_RESET=$'\033[0m'
else
  C_BOLD="" C_DIM="" C_GREEN="" C_YELLOW="" C_BLUE="" C_RED="" C_RESET=""
fi

log()  { printf "%s==>%s %s\n" "$C_BLUE$C_BOLD" "$C_RESET" "$*"; }
ok()   { printf "  %s[ok]%s %s\n" "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf "  %s[warn]%s %s\n" "$C_YELLOW" "$C_RESET" "$*" >&2; }
err()  { printf "  %s[error]%s %s\n" "$C_RED" "$C_RESET" "$*" >&2; }
die()  { err "$*"; exit 1; }

usage() {
  cat <<'EOF'
devbox — Portable Offline Development & Security Tool Installer

USAGE:
  install.sh [OPTIONS] [SUBDIVISIONS / BUNDLES]

SUBDIVISION PRESETS:
  --dev               1. Development (dev-cli, dev-python, dev-rust, dev-cpp, dev-nvim-config)
  --dev-lite          1. Development lite (dev-cli, dev-python, dev-nvim-config)
  --sec               2. Security core (sec-go, sec-cli)
  --sec-full          2. Security full (+ sec-seclists, sec-burp, sec-metasploit)
  --all               Both --dev and --sec

INDIVIDUAL BUNDLES:
  Development:
    --dev-cli           neovim, oh-my-zsh, tmux, gh, lazygit, rg, fd, fzf, zoxide, bat,
                        eza, lsd, jq, yq, pandoc, btop, btm, duf, bore, gum, fastfetch, 7zz, docker CLI
    --dev-python        Standalone Python 3 + uv + offline wheels (pipx, glances)
    --dev-rust          Standalone Rust toolchain (rustc, cargo, rustfmt, clippy)
    --dev-cpp           cmake, ninja, meson, LLVM/clang (uses host C libraries)
    --dev-nvim-config   Active LazyVim config (~/.config/nvim only; backs up existing)

  Security:
    --sec-go            Standalone Go toolchain (go, gofmt)
    --sec-cli           gobuster, sqlmap, nikto, penelope, htb-terminal, nmap, socat, nc, hydra, john
    --sec-seclists      SecLists wordlists (~520 MB; exports $SECLISTS)
    --sec-burp          Burp Suite Community JAR + launcher shim
    --sec-metasploit    Metasploit Framework offline bundle

OPTIONS:
  --prefix <dir>        Install location (default: ~/.local/devbox)
  --repo <OWNER/REPO>   GitHub repo hosting Releases (auto-read from manifest.json)
  --tag <tag>           Release tag (default: from manifest.json or v1.0.0)
  --pages-url <url>     Base GitHub Pages URL (for manifest.json / Pages-hosted bundles)
  --local-dir <dir>     Install 100% offline from local directory of .tar.gz bundles
  --list                List available subdivisions, bundles, and checksums
  --verify              Verify installed devbox prefix and binaries
  --uninstall           Remove $DEVBOX_HOME (never deletes ~/.config/nvim)
  --no-verify-sha       Skip SHA-256 verification (only for custom local builds)
  -h, --help            Show this help
EOF
}

detect_platform() {
  local os arch
  os="$(uname -s | tr '[:upper:]' '[:lower:]')"
  arch="$(uname -m)"
  case "$os" in
    linux)  os="linux" ;;
    darwin) os="darwin" ;;
    *) die "Unsupported OS: $os (supported: Linux, macOS)" ;;
  esac
  case "$arch" in
    x86_64|amd64)  arch="x86_64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) die "Unsupported architecture: $arch (supported: x86_64, arm64)" ;;
  esac
  printf "%s-%s" "$os" "$arch"
}

is_os_independent() {
  case "$1" in
    dev-nvim-config|sec-seclists|sec-burp) return 0 ;;
    *) return 1 ;;
  esac
}

download() {
  local url="$1" dest="$2"
  if command -v wget >/dev/null 2>&1; then
    wget -q --show-progress -O "$dest" "$url" 2>/dev/null || wget -q -O "$dest" "$url"
  elif command -v curl >/dev/null 2>&1; then
    curl -fsSL -o "$dest" "$url"
  else
    die "Neither wget nor curl is installed."
  fi
}

compute_sha256() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$file" | awk '{print $1}'
  elif command -v openssl >/dev/null 2>&1; then
    openssl dgst -sha256 "$file" | awk '{print $NF}'
  else
    die "No SHA-256 utility found (sha256sum, shasum, or openssl)."
  fi
}

add_bundle() {
  local b="$1" existing
  if [ "${#SELECTED_BUNDLES[@]}" -gt 0 ]; then
    for existing in "${SELECTED_BUNDLES[@]}"; do
      [ "$existing" = "$b" ] && return 0
    done
  fi
  SELECTED_BUNDLES+=("$b")
}

# Parse args
while [ $# -gt 0 ]; do
  case "$1" in
    --dev)      for b in "${DEV_DEFAULT[@]}"; do add_bundle "$b"; done ;;
    --dev-lite) for b in "${DEV_LITE[@]}"; do add_bundle "$b"; done ;;
    --sec)      for b in "${SEC_DEFAULT[@]}"; do add_bundle "$b"; done ;;
    --sec-full) for b in "${SEC_FULL[@]}"; do add_bundle "$b"; done ;;
    --all)
      for b in "${DEV_DEFAULT[@]}"; do add_bundle "$b"; done
      for b in "${SEC_DEFAULT[@]}"; do add_bundle "$b"; done
      ;;
    --dev-cli|--dev-python|--dev-rust|--dev-cpp|--dev-nvim-config|\
    --sec-go|--sec-cli|--sec-seclists|--sec-burp|--sec-metasploit)
      add_bundle "${1#--}"
      ;;
    --prefix)      shift; DEVBOX_HOME="${1:?Missing --prefix value}" ;;
    --repo)        shift; DEVBOX_REPO="${1:?Missing --repo value}" ;;
    --tag)         shift; DEVBOX_RELEASE_TAG="${1:?Missing --tag value}" ;;
    --pages-url)   shift; DEVBOX_PAGES_URL="${1:?Missing --pages-url value}" ;;
    --local-dir)   shift; LOCAL_DIR="${1:?Missing --local-dir value}" ;;
    --list)        ACTION="list" ;;
    --verify)      ACTION="verify" ;;
    --uninstall)   ACTION="uninstall" ;;
    --no-verify-sha) VERIFY_SHA=0 ;;
    -h|--help)     usage; exit 0 ;;
    *)             die "Unknown argument: $1 (run with --help)" ;;
  esac
  shift
done

# Auto-detect script directory if run locally
SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

fetch_manifest_and_sums() {
  local workdir="$1"
  MANIFEST_FILE="$workdir/manifest.json"
  SUMS_FILE="$workdir/SHA256SUMS"

  if [ -n "$LOCAL_DIR" ]; then
    [ -f "$LOCAL_DIR/manifest.json" ] && cp "$LOCAL_DIR/manifest.json" "$MANIFEST_FILE"
    [ -f "$LOCAL_DIR/SHA256SUMS" ] && cp "$LOCAL_DIR/SHA256SUMS" "$SUMS_FILE"
    # Fallback to repo docs/ if running locally from the repo
    if [ ! -f "$MANIFEST_FILE" ] && [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/manifest.json" ]; then
      cp "$SCRIPT_DIR/manifest.json" "$MANIFEST_FILE"
    fi
    if [ ! -f "$SUMS_FILE" ] && [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/SHA256SUMS" ]; then
      cp "$SCRIPT_DIR/SHA256SUMS" "$SUMS_FILE"
    fi
    return 0
  fi

  if [ -n "$DEVBOX_PAGES_URL" ]; then
    local base="${DEVBOX_PAGES_URL%/}"
    download "$base/manifest.json" "$MANIFEST_FILE" 2>/dev/null || true
    download "$base/SHA256SUMS" "$SUMS_FILE" 2>/dev/null || true
  elif [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/manifest.json" ]; then
    cp "$SCRIPT_DIR/manifest.json" "$MANIFEST_FILE"
    [ -f "$SCRIPT_DIR/SHA256SUMS" ] && cp "$SCRIPT_DIR/SHA256SUMS" "$SUMS_FILE"
  fi

  # Extract repo & release_tag from manifest.json if not overridden via CLI
  if [ -f "$MANIFEST_FILE" ]; then
    if [ -z "$DEVBOX_REPO" ]; then
      DEVBOX_REPO="$(awk -F'"' '/"repo"[[:space:]]*:/ {print $4; exit}' "$MANIFEST_FILE")"
    fi
    local mtag
    mtag="$(awk -F'"' '/"release_tag"[[:space:]]*:/ {print $4; exit}' "$MANIFEST_FILE")"
    [ -n "$mtag" ] && DEVBOX_RELEASE_TAG="$mtag"
  fi
}

lookup_expected_sha() {
  local fname="$1" sums_file="$2"
  [ -f "$sums_file" ] || return 0
  awk -v f="$fname" '$2 == f {print $1; exit}' "$sums_file"
}

lookup_manifest_url() {
  local fname="$1" manifest_file="$2"
  [ -f "$manifest_file" ] || return 0
  # Find the "url": "..." line immediately following "filename": "<fname>"
  awk -v f="$fname" '
    index($0, "\"" f "\"") > 0 { found=1; next }
    found && /"url"[[:space:]]*:/ {
      sub(/^.*"url"[[:space:]]*:[[:space:]]*"/, "")
      sub(/".*$/, "")
      print
      exit
    }
  ' "$manifest_file"
}

write_env_script() {
  cat > "$DEVBOX_HOME/env.sh" <<EOF
# Source this file to activate your local devbox environment:
#   source "$DEVBOX_HOME/env.sh"
export DEVBOX_HOME="$DEVBOX_HOME"
export PATH="\$DEVBOX_HOME/bin:\$DEVBOX_HOME/opt/python/bin:\$DEVBOX_HOME/opt/rust/bin:\$DEVBOX_HOME/opt/go/bin:\$DEVBOX_HOME/opt/llvm/bin:\$DEVBOX_HOME/opt/cmake/bin:\$DEVBOX_HOME/opt/neovim/bin:\$PATH"
[ -d "\$DEVBOX_HOME/opt/go" ] && export GOROOT="\$DEVBOX_HOME/opt/go"
[ -d "\$DEVBOX_HOME/share/seclists" ] && export SECLISTS="\$DEVBOX_HOME/share/seclists"
[ -d "\$DEVBOX_HOME/share/oh-my-zsh" ] && export DEVBOX_ZSH="\$DEVBOX_HOME/share/oh-my-zsh"
EOF
  ok "Wrote $DEVBOX_HOME/env.sh (dotfiles untouched)"
}

install_post_hooks() {
  local bundle_id="$1" stage_dir="$2"

  # 1. Copy bin/, opt/, share/, wheels/ into $DEVBOX_HOME
  for sub in bin opt share wheels; do
    if [ -d "$stage_dir/$sub" ]; then
      mkdir -p "$DEVBOX_HOME/$sub"
      cp -a "$stage_dir/$sub/." "$DEVBOX_HOME/$sub/"
    fi
  done

  # 2. Rust standalone offline installer
  if [ "$bundle_id" = "dev-rust" ] && [ -x "$DEVBOX_HOME/opt/rust-installer/install.sh" ]; then
    log "Installing Rust toolchain locally into $DEVBOX_HOME/opt/rust (offline)..."
    "$DEVBOX_HOME/opt/rust-installer/install.sh" \
      --prefix="$DEVBOX_HOME/opt/rust" \
      --without=rust-docs >/dev/null
    rm -rf "$DEVBOX_HOME/opt/rust-installer"
    for rbin in rustc cargo rustfmt clippy-driver; do
      if [ -x "$DEVBOX_HOME/opt/rust/bin/$rbin" ]; then
        ln -sf "$DEVBOX_HOME/opt/rust/bin/$rbin" "$DEVBOX_HOME/bin/$rbin"
      fi
    done
    ok "Rust toolchain ready in $DEVBOX_HOME/opt/rust"
  fi

  # 3. Offline Python wheels (pipx, glances, meson, htb-terminal)
  if [ -d "$stage_dir/wheels" ]; then
    local pybin=""
    if [ -x "$DEVBOX_HOME/opt/python/bin/python3" ]; then
      pybin="$DEVBOX_HOME/opt/python/bin/python3"
    elif command -v python3 >/dev/null 2>&1; then
      pybin="$(command -v python3)"
    fi
    if [ -n "$pybin" ]; then
      for wdir in "$stage_dir/wheels"/*; do
        [ -d "$wdir" ] || continue
        local pkg_name
        pkg_name="$(basename "$wdir")"
        if [ -x "$DEVBOX_HOME/bin/uv" ]; then
          "$DEVBOX_HOME/bin/uv" pip install --python "$pybin" --no-index --find-links "$wdir" "$pkg_name" >/dev/null 2>&1 \
            && ok "Installed offline Python package: $pkg_name" \
            || warn "Could not offline-install $pkg_name via uv (wheels saved in $DEVBOX_HOME/wheels/$pkg_name)"
        else
          "$pybin" -m pip install --no-index --find-links "$wdir" "$pkg_name" >/dev/null 2>&1 \
            && ok "Installed offline Python package: $pkg_name" \
            || warn "Could not offline-install $pkg_name via pip (wheels saved in $DEVBOX_HOME/wheels/$pkg_name)"
        fi
      done
    else
      warn "No python3 found to install wheels yet; install --dev-python first."
    fi
  fi

  # 4. Neovim config ONLY (never touches other dotfiles; safely backs up existing ~/.config/nvim)
  if [ "$bundle_id" = "dev-nvim-config" ] && [ -d "$stage_dir/configs/nvim" ]; then
    local nvim_cfg="${XDG_CONFIG_HOME:-$HOME/.config}/nvim"
    if [ -d "$nvim_cfg" ] || [ -L "$nvim_cfg" ]; then
      local backup="${nvim_cfg}.bak.$(date +%Y%m%d-%H%M%S)"
      mv "$nvim_cfg" "$backup"
      warn "Backed up existing Neovim config to $backup"
    fi
    mkdir -p "$nvim_cfg"
    cp -a "$stage_dir/configs/nvim/." "$nvim_cfg/"
    ok "Installed Neovim config to $nvim_cfg"
  fi

  # Record installed bundle metadata
  mkdir -p "$DEVBOX_HOME/installed"
  if [ -f "$stage_dir/BUNDLE_META.json" ]; then
    cp "$stage_dir/BUNDLE_META.json" "$DEVBOX_HOME/installed/${bundle_id}.json"
  fi
}

do_list() {
  local tmpdir
  tmpdir="$(mktemp -d)"
  trap 'rm -rf "$tmpdir"' RETURN
  fetch_manifest_and_sums "$tmpdir"
  printf "\n%sdevbox Bundle Catalog%s (platform: %s)\n" "$C_BOLD" "$C_RESET" "$(detect_platform)"
  printf "\n%s1. Development (--dev)%s\n" "$C_BOLD" "$C_RESET"
  printf "  %-18s  %s\n" "dev-cli"         "neovim, oh-my-zsh, tmux, gh, lazygit, rg, fd, fzf, zoxide, bat, eza, lsd, jq, yq, pandoc, btop, btm, duf, bore, gum, fastfetch, 7zz, docker CLI"
  printf "  %-18s  %s\n" "dev-python"      "Standalone Python 3 + uv + offline wheels (pipx, glances)"
  printf "  %-18s  %s\n" "dev-rust"        "Standalone Rust toolchain (rustc, cargo, rustfmt, clippy)"
  printf "  %-18s  %s\n" "dev-cpp"         "cmake, ninja, meson, LLVM/clang (uses host C libraries)"
  printf "  %-18s  %s\n" "dev-nvim-config" "Active LazyVim config (~/.config/nvim only; OS-independent)"
  printf "\n%s2. Security (--sec)%s\n" "$C_BOLD" "$C_RESET"
  printf "  %-18s  %s\n" "sec-go"          "Standalone Go toolchain (go, gofmt)"
  printf "  %-18s  %s\n" "sec-cli"         "gobuster, sqlmap, nikto, penelope, htb-terminal, nmap, socat, nc, hydra, john"
  printf "  %-18s  %s\n" "sec-seclists"    "SecLists wordlists [opt-in / --sec-full]"
  printf "  %-18s  %s\n" "sec-burp"        "Burp Suite Community JAR [opt-in / --sec-full]"
  printf "  %-18s  %s\n" "sec-metasploit"  "Metasploit Framework [opt-in / --sec-full]"
  if [ -f "$SUMS_FILE" ] && [ -s "$SUMS_FILE" ]; then
    printf "\n%sAvailable Published Checksums:%s\n" "$C_DIM" "$C_RESET"
    sed 's/^/  /' "$SUMS_FILE"
  fi
  printf "\n"
}

do_verify() {
  log "Verifying devbox installation at $DEVBOX_HOME"
  if [ ! -d "$DEVBOX_HOME" ]; then
    die "Not installed: $DEVBOX_HOME does not exist."
  fi
  if [ -d "$DEVBOX_HOME/installed" ]; then
    log "Installed bundles:"
    for f in "$DEVBOX_HOME/installed"/*.json; do
      [ -f "$f" ] || continue
      ok "$(basename "$f" .json)"
    done
  fi
  if [ -d "$DEVBOX_HOME/bin" ]; then
    log "Exposed binaries in $DEVBOX_HOME/bin:"
    ls -1 "$DEVBOX_HOME/bin" | sed 's/^/    /'
  fi
  [ -f "$DEVBOX_HOME/env.sh" ] && ok "env.sh present" || warn "env.sh missing"
}

do_uninstall() {
  if [ ! -d "$DEVBOX_HOME" ]; then
    warn "Nothing to remove ($DEVBOX_HOME does not exist)."
    return 0
  fi
  rm -rf "$DEVBOX_HOME"
  ok "Removed $DEVBOX_HOME (your ~/.config/nvim and dotfiles were NOT deleted)."
}

interactive_select() {
  printf "\n%sSelect what to install into %s:%s\n" "$C_BOLD" "$DEVBOX_HOME" "$C_RESET"
  printf "  1) Development (--dev)\n"
  printf "  2) Development Lite (--dev-lite: CLI + Python + Neovim config)\n"
  printf "  3) Security Core (--sec: Go + Security CLIs)\n"
  printf "  4) Security Full (--sec-full: + SecLists, Burp, Metasploit)\n"
  printf "  5) Both Development + Security Core (--all)\n"
  printf "Choice [1-5]: "
  local choice=""
  read -r choice </dev/tty || choice="5"
  case "$choice" in
    1) for b in "${DEV_DEFAULT[@]}"; do add_bundle "$b"; done ;;
    2) for b in "${DEV_LITE[@]}"; do add_bundle "$b"; done ;;
    3) for b in "${SEC_DEFAULT[@]}"; do add_bundle "$b"; done ;;
    4) for b in "${SEC_FULL[@]}"; do add_bundle "$b"; done ;;
    *) for b in "${DEV_DEFAULT[@]}"; do add_bundle "$b"; done
       for b in "${SEC_DEFAULT[@]}"; do add_bundle "$b"; done ;;
  esac
}

case "$ACTION" in
  list)      do_list; exit 0 ;;
  verify)    do_verify; exit 0 ;;
  uninstall) do_uninstall; exit 0 ;;
esac

if [ "${#SELECTED_BUNDLES[@]}" -eq 0 ]; then
  if [ -t 0 ] || [ -e /dev/tty ]; then
    interactive_select
  else
    die "No bundles selected. Pass --dev, --sec, --all, or specific --<bundle> flags (see --help)."
  fi
fi

PLATFORM="$(detect_platform)"
WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

log "Target platform: $PLATFORM"
log "Install prefix:  $DEVBOX_HOME"
fetch_manifest_and_sums "$WORKDIR"
mkdir -p "$DEVBOX_HOME/bin"

INSTALLED_COUNT=0
for bundle_id in "${SELECTED_BUNDLES[@]}"; do
  target="$PLATFORM"
  is_os_independent "$bundle_id" && target="any"
  fname="devbox-${bundle_id}-${target}.tar.gz"
  archive="$WORKDIR/$fname"

  log "Fetching bundle: $bundle_id ($target)"

  if [ -n "$LOCAL_DIR" ]; then
    if [ -f "$LOCAL_DIR/$fname" ]; then
      cp "$LOCAL_DIR/$fname" "$archive"
    else
      die "Local archive not found: $LOCAL_DIR/$fname"
    fi
  else
    url="$(lookup_manifest_url "$fname" "$MANIFEST_FILE")"
    if [ -n "$url" ] && [[ "$url" != http* ]]; then
      if [ -n "$DEVBOX_PAGES_URL" ]; then
        url="${DEVBOX_PAGES_URL%/}/${url}"
      elif [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/$url" ]; then
        cp "$SCRIPT_DIR/$url" "$archive"
        url=""
      fi
    fi
    if [ ! -f "$archive" ]; then
      if [ -z "$url" ]; then
        [ -n "$DEVBOX_REPO" ] || die "Could not determine GitHub repo. Pass --repo OWNER/REPO or --pages-url URL."
        url="https://github.com/${DEVBOX_REPO}/releases/download/${DEVBOX_RELEASE_TAG}/${fname}"
      fi
      if ! download "$url" "$archive"; then
        err "Failed to download $url"
        err "Hint: Make sure GitHub Release '${DEVBOX_RELEASE_TAG}' is published (GitHub Actions -> 'Build & Publish devbox Releases')."
        exit 1
      fi
    fi
  fi

  if [ "$VERIFY_SHA" -eq 1 ]; then
    expected="$(lookup_expected_sha "$fname" "$SUMS_FILE")"
    if [ -n "$expected" ]; then
      actual="$(compute_sha256 "$archive")"
      if [ "$actual" != "$expected" ]; then
        err "SHA-256 mismatch for $fname!"
        err "  expected: $expected"
        err "  actual:   $actual"
        exit 1
      fi
      ok "SHA-256 verified (${actual:0:16}...)"
    else
      warn "No checksum entry in SHA256SUMS for $fname; skipping verification."
    fi
  fi

  stage="$WORKDIR/stage-$bundle_id"
  mkdir -p "$stage"
  tar -xzf "$archive" -C "$stage"
  install_post_hooks "$bundle_id" "$stage"
  INSTALLED_COUNT=$((INSTALLED_COUNT + 1))
done

write_env_script

printf "\n%sDone! Installed %d bundle(s) locally into %s%s\n" "$C_GREEN$C_BOLD" "$INSTALLED_COUNT" "$DEVBOX_HOME" "$C_RESET"
printf "\nTo activate in your current shell (no dotfiles were modified):\n"
printf "  %ssource \"%s/env.sh\"%s\n\n" "$C_BOLD" "$DEVBOX_HOME" "$C_RESET"
