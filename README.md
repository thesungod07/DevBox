# devbox

Portable, self-contained **Development** and **Security** toolkits hosted entirely on your own GitHub repo (**GitHub Pages** for `install.sh`, `manifest.json`, and web portal + **GitHub Releases** for `.tar.gz` bundles).

- **Targets**: Linux `x86_64` & macOS (`arm64` / `x86_64`)
- **Offline after download**: The target device only talks to your GitHub repo (`wget`) — zero external package managers or internet fetches during installation.
- **Non-invasive**: Installs strictly into `~/.local/devbox` with zero `sudo` and never modifies your dotfiles (`.zshrc`, `.bashrc`, `.gitconfig`). Only your approved active `~/.config/nvim` config is packaged (with automatic backup on install).
- **Verified**: Every `.tar.gz` archive is verified against `SHA256SUMS` before extraction.

---

## Quick Start (On Any New Device)

Use **`curl`** (built into macOS and almost every Linux distro) or **`wget`**:

```bash
# Everything (1. Development + 2. Security core)
curl -fsSL thesungod07.github.io/DevBox/all | bash

# 1. Development only
curl -fsSL thesungod07.github.io/DevBox/dev | bash

# 2. Security core only
curl -fsSL thesungod07.github.io/DevBox/sec | bash

# Interactive menu or custom flags
curl -fsSL thesungod07.github.io/DevBox/i | bash
curl -fsSL thesungod07.github.io/DevBox/i | bash -s -- --dev-cli --dev-nvim-config --sec-go

# Same commands work with wget:
#   wget -qO- thesungod07.github.io/DevBox/all | bash

# Activate in your current shell (dotfiles untouched)
source "$HOME/.local/devbox/env.sh"
```

### Air-Gapped / USB Offline Install
If you already have the `.tar.gz` files locally (e.g., on a USB drive):
```bash
./install.sh --local-dir ./dist --dev-nvim-config --dev-cli
```

---

## Subdivisions & Bundles

### 1. Development (`--dev`)
| Bundle | Flag | Contents |
|---|---|---|
| Core CLI, Editor & Shell | `--dev-cli` | `neovim`, `oh-my-zsh`, `tmux`, `gh`, `lazygit`, `rg`, `fd`, `fzf`, `zoxide`, `bat`, `eza`, `lsd`, `jq`, `yq`, `pandoc`, `btop`, `btm`, `duf`, `bore`, `gum`, `fastfetch`, `7zz`, `docker` CLI |
| Python + uv | `--dev-python` | Relocatable standalone Python 3 + `uv` + offline wheelhouse (`pipx`, `glances`) |
| Rust | `--dev-rust` | Official standalone `rustc`, `cargo`, `rustfmt`, `clippy` |
| C/C++ Build Tools | `--dev-cpp` | `cmake`, `ninja`, `meson`, LLVM/`clang` (uses host system C libraries/glibc) |
| Neovim Config | `--dev-nvim-config` | Active `~/.config/nvim` LazyVim files only (no plugins, no dotfiles) |

### 2. Security (`--sec`)
| Bundle | Flag | Contents |
|---|---|---|
| Go Toolchain | `--sec-go` | Relocatable standalone Go (`go`, `gofmt`) |
| Core Pentest CLIs | `--sec-cli` | `gobuster`, `sqlmap`, `nikto`, `penelope`, `htb-terminal`, portable `nmap`, `socat`, `nc`, `hydra`, `john` |
| SecLists *(opt-in)* | `--sec-seclists` | Full SecLists wordlists (exports `$SECLISTS`) |
| Burp Suite *(opt-in)* | `--sec-burp` | Burp Suite Community JAR + launcher shim |
| Metasploit *(opt-in)* | `--sec-metasploit` | Metasploit Framework offline bundle |

---

## Publishing to Your GitHub Repo

1. Create a GitHub repository (e.g., `devbox`) and push this directory:
   ```bash
   git add .
   git commit -m "Initial devbox setup"
   git remote add origin git@github.com:<your-username>/devbox.git
   git push -u origin main
   ```
2. In GitHub **Settings -> Pages**, set **Source** to **GitHub Actions**.
3. Trigger the multi-platform Release build in **Actions -> Build & Publish devbox Releases -> Run workflow** (or push a tag `git tag v1.0.0 && git push --tags`).
   - GitHub Actions builds all `.tar.gz` bundles for `linux-x86_64`, `darwin-arm64`, `darwin-x86_64`, and `any`, uploads them to the GitHub Release, updates `docs/manifest.json` & `docs/SHA256SUMS`, and redeploys GitHub Pages automatically.

---

## Building Locally

```bash
# Inspect catalog
python3 builder/build.py --list

# Build lightweight offline snapshot locally (no internet required)
python3 builder/build.py --bundles dev-nvim-config --targets any --from-local --copy-small-to-pages --update-docs

# Build portable upstream releases locally (requires internet)
python3 builder/build.py --bundles dev-cli,dev-python,sec-go,sec-cli --targets linux-x86_64 --repo <user>/devbox --release-tag v1.0.0 --update-docs
```
