"""Tool & bundle catalog for devbox.

Two top-level subdivisions:
  1. development (--dev): Editor, shell, modern CLI, Python/uv, Rust, C/C++ toolchain, Neovim config
  2. security    (--sec): Go toolchain, network/pentest CLIs, SecLists, Burp Suite, Metasploit

Each bundle packages official portable/static upstream releases (Linux x86_64 + macOS arm64/x86_64)
or OS-independent archives (.tar.gz) so the target machine needs ZERO internet beyond downloading
from your GitHub repo (Pages + Releases) and ZERO root/sudo access.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


TARGETS = ("linux-x86_64", "linux-arm64", "darwin-arm64", "darwin-x86_64")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    # Source type:
    # - "github_release": fetch latest release asset matching regex per target
    # - "url": direct templated URL per target
    # - "python_wheel": downloaded into bundle wheels/ for offline uv/pip install
    # - "git_tarball": GitHub default branch / tag source tarball (OS-independent)
    # - "local_copy": copied directly from repo (e.g., configs/nvim)
    # - "local_host_dir": optional local-machine packaging fallback (no internet)
    source_type: str
    repo: str = ""
    # Regex patterns per target ("any" applies to all targets)
    asset_patterns: Dict[str, str] = field(default_factory=dict)
    # Direct URLs per target
    urls: Dict[str, str] = field(default_factory=dict)
    # Binary names to expose in bundle bin/ (empty => install whole tree to opt/<name>)
    binaries: List[str] = field(default_factory=list)
    # Install mode inside bundle: "bin" | "opt" | "share" | "wheel" | "config"
    install_mode: str = "bin"
    # Optional subdirectory inside opt/ or share/
    subdir: str = ""
    # Optional wrapper script template (uses {opt_dir})
    wrapper_name: str = ""
    wrapper_cmd: str = ""
    # Optional local fallback path on CachyOS/Arch host when building offline
    local_paths: List[str] = field(default_factory=list)
    notes: str = ""


@dataclass(frozen=True)
class BundleSpec:
    id: str
    subdivision: str  # "development" | "security"
    title: str
    description: str
    os_independent: bool = False
    default_in_subdivision: bool = True
    approx_size_mb: str = ""
    tools: List[ToolSpec] = field(default_factory=list)
    post_install_note: str = ""


# =============================================================================
# SUBDIVISION 1: DEVELOPMENT
# =============================================================================

DEV_CLI_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="neovim",
        description="Hyperextensible Vim-based text editor",
        source_type="github_release",
        repo="neovim/neovim",
        asset_patterns={
            "linux-x86_64": r"^nvim-linux-x86_64\.tar\.gz$",
            "linux-arm64": r"^nvim-linux-arm64\.tar\.gz$",
            "darwin-arm64": r"^nvim-macos-arm64\.tar\.gz$",
            "darwin-x86_64": r"^nvim-macos-x86_64\.tar\.gz$",
        },
        install_mode="opt",
        subdir="neovim",
        wrapper_name="nvim",
        wrapper_cmd='exec "$DEVBOX_HOME/opt/neovim/bin/nvim" "$@"',
    ),
    ToolSpec(
        name="oh-my-zsh",
        description="Oh My Zsh framework (installed locally, does not modify ~/.zshrc)",
        source_type="git_tarball",
        repo="ohmyzsh/ohmyzsh",
        install_mode="share",
        subdir="oh-my-zsh",
        local_paths=["~/.oh-my-zsh"],
    ),
    ToolSpec(
        name="gh",
        description="GitHub CLI",
        source_type="github_release",
        repo="cli/cli",
        asset_patterns={
            "linux-x86_64": r"^gh_.*_linux_amd64\.tar\.gz$",
            "linux-arm64": r"^gh_.*_linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^gh_.*_macOS_arm64\.zip$",
            "darwin-x86_64": r"^gh_.*_macOS_amd64\.zip$",
        },
        binaries=["gh"],
    ),
    ToolSpec(
        name="lazygit",
        description="Terminal UI for git commands",
        source_type="github_release",
        repo="jesseduffield/lazygit",
        asset_patterns={
            "linux-x86_64": r"^lazygit_.*_linux_x86_64\.tar\.gz$",
            "linux-arm64": r"^lazygit_.*_linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^lazygit_.*_darwin_arm64\.tar\.gz$",
            "darwin-x86_64": r"^lazygit_.*_darwin_x86_64\.tar\.gz$",
        },
        binaries=["lazygit"],
    ),
    ToolSpec(
        name="ripgrep",
        description="Fast regex line search (rg)",
        source_type="github_release",
        repo="BurntSushi/ripgrep",
        asset_patterns={
            "linux-x86_64": r"^ripgrep-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^ripgrep-.*-aarch64-unknown-linux-gnu\.tar\.gz$",
            "darwin-arm64": r"^ripgrep-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^ripgrep-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["rg"],
    ),
    ToolSpec(
        name="fd",
        description="Fast and user-friendly alternative to find",
        source_type="github_release",
        repo="sharkdp/fd",
        asset_patterns={
            "linux-x86_64": r"^fd-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^fd-.*-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^fd-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^fd-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["fd"],
    ),
    ToolSpec(
        name="fzf",
        description="Command-line fuzzy finder",
        source_type="github_release",
        repo="junegunn/fzf",
        asset_patterns={
            "linux-x86_64": r"^fzf-.*-linux_amd64\.tar\.gz$",
            "linux-arm64": r"^fzf-.*-linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^fzf-.*-darwin_arm64\.tar\.gz$",
            "darwin-x86_64": r"^fzf-.*-darwin_amd64\.tar\.gz$",
        },
        binaries=["fzf"],
    ),
    ToolSpec(
        name="zoxide",
        description="Smarter cd command",
        source_type="github_release",
        repo="ajeetdsouza/zoxide",
        asset_patterns={
            "linux-x86_64": r"^zoxide-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^zoxide-.*-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^zoxide-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^zoxide-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["zoxide"],
    ),
    ToolSpec(
        name="bat",
        description="cat clone with syntax highlighting",
        source_type="github_release",
        repo="sharkdp/bat",
        asset_patterns={
            "linux-x86_64": r"^bat-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^bat-.*-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^bat-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^bat-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["bat"],
    ),
    ToolSpec(
        name="eza",
        description="Modern replacement for ls",
        source_type="github_release",
        repo="eza-community/eza",
        asset_patterns={
            "linux-x86_64": r"^eza_x86_64-unknown-linux-musl\.tar\.gz$",
        },
        binaries=["eza"],
        notes="Official upstream provides Linux musl tarballs; macOS users can install via cargo or host pkg manager.",
    ),
    ToolSpec(
        name="lsd",
        description="Next-gen ls with icons & colors",
        source_type="github_release",
        repo="lsd-rs/lsd",
        asset_patterns={
            "linux-x86_64": r"^lsd-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^lsd-.*-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^lsd-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^lsd-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["lsd"],
    ),
    ToolSpec(
        name="jq",
        description="Lightweight JSON processor",
        source_type="github_release",
        repo="jqlang/jq",
        asset_patterns={
            "linux-x86_64": r"^jq-linux-amd64$",
            "linux-arm64": r"^jq-linux-arm64$",
            "darwin-arm64": r"^jq-macos-arm64$",
            "darwin-x86_64": r"^jq-macos-amd64$",
        },
        binaries=["jq"],
    ),
    ToolSpec(
        name="yq",
        description="Portable YAML/JSON/XML processor",
        source_type="github_release",
        repo="mikefarah/yq",
        asset_patterns={
            "linux-x86_64": r"^yq_linux_amd64$",
            "linux-arm64": r"^yq_linux_arm64$",
            "darwin-arm64": r"^yq_darwin_arm64$",
            "darwin-x86_64": r"^yq_darwin_amd64$",
        },
        binaries=["yq"],
    ),
    ToolSpec(
        name="pandoc",
        description="Universal document converter",
        source_type="github_release",
        repo="jgm/pandoc",
        asset_patterns={
            "linux-x86_64": r"^pandoc-.*-linux-amd64\.tar\.gz$",
            "linux-arm64": r"^pandoc-.*-linux-arm64\.tar\.gz$",
            "darwin-arm64": r"^pandoc-.*-arm64-macOS\.zip$",
            "darwin-x86_64": r"^pandoc-.*-x86_64-macOS\.zip$",
        },
        binaries=["pandoc"],
    ),
    ToolSpec(
        name="bottom",
        description="Cross-platform graphical process/system monitor (btm)",
        source_type="github_release",
        repo="ClementTsang/bottom",
        asset_patterns={
            "linux-x86_64": r"^bottom_x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^bottom_aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^bottom_aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^bottom_x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["btm"],
    ),
    ToolSpec(
        name="btop",
        description="Resource monitor (CPU, memory, disks, network)",
        source_type="github_release",
        repo="aristocratos/btop",
        asset_patterns={
            "linux-x86_64": r"^btop-x86_64-unknown-linux-musl\.tbz$",
        },
        binaries=["btop"],
    ),
    ToolSpec(
        name="duf",
        description="Disk Usage/Free utility",
        source_type="github_release",
        repo="muesli/duf",
        asset_patterns={
            "linux-x86_64": r"^duf_.*_linux_x86_64\.tar\.gz$",
            "linux-arm64": r"^duf_.*_linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^duf_.*_darwin_arm64\.tar\.gz$",
            "darwin-x86_64": r"^duf_.*_darwin_x86_64\.tar\.gz$",
        },
        binaries=["duf"],
    ),
    ToolSpec(
        name="bore",
        description="Modern TCP tunnel CLI",
        source_type="github_release",
        repo="ekzhang/bore",
        asset_patterns={
            "linux-x86_64": r"^bore-.*-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^bore-.*-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^bore-.*-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^bore-.*-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["bore"],
    ),
    ToolSpec(
        name="gum",
        description="Glamorous shell script prompts & UI",
        source_type="github_release",
        repo="charmbracelet/gum",
        asset_patterns={
            "linux-x86_64": r"^gum_.*_Linux_x86_64\.tar\.gz$",
            "linux-arm64": r"^gum_.*_Linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^gum_.*_Darwin_arm64\.tar\.gz$",
            "darwin-x86_64": r"^gum_.*_Darwin_x86_64\.tar\.gz$",
        },
        binaries=["gum"],
    ),
    ToolSpec(
        name="fastfetch",
        description="Fast system information fetcher",
        source_type="github_release",
        repo="fastfetch-cli/fastfetch",
        asset_patterns={
            "linux-x86_64": r"^fastfetch-linux-amd64\.tar\.gz$",
            "linux-arm64": r"^fastfetch-linux-aarch64\.tar\.gz$",
            "darwin-arm64": r"^fastfetch-macos-universal\.tar\.gz$",
            "darwin-x86_64": r"^fastfetch-macos-universal\.tar\.gz$",
        },
        binaries=["fastfetch"],
    ),
    ToolSpec(
        name="7zz",
        description="7-Zip standalone CLI archiver",
        source_type="github_release",
        repo="ip7z/7zip",
        asset_patterns={
            "linux-x86_64": r"^7z.*-linux-x64\.tar\.xz$",
            "linux-arm64": r"^7z.*-linux-arm64\.tar\.xz$",
            "darwin-arm64": r"^7z.*-mac\.tar\.xz$",
            "darwin-x86_64": r"^7z.*-mac\.tar\.xz$",
        },
        binaries=["7zz"],
    ),
    ToolSpec(
        name="tmux",
        description="Terminal multiplexer (portable static Linux build)",
        source_type="github_release",
        repo="nelsonenzo/tmux-appimage",
        asset_patterns={
            "linux-x86_64": r"^tmux\.appimage$",
        },
        binaries=["tmux"],
        notes="Linux uses self-contained tmux build; macOS uses host/Homebrew tmux if needed.",
    ),
    ToolSpec(
        name="docker-cli",
        description="Docker standalone CLI client",
        source_type="url",
        urls={
            "linux-x86_64": "https://download.docker.com/linux/static/stable/x86_64/docker-27.5.1.tgz",
            "linux-arm64": "https://download.docker.com/linux/static/stable/aarch64/docker-27.5.1.tgz",
            "darwin-arm64": "https://download.docker.com/mac/static/stable/aarch64/docker-27.5.1.tgz",
            "darwin-x86_64": "https://download.docker.com/mac/static/stable/x86_64/docker-27.5.1.tgz",
        },
        binaries=["docker"],
        notes="Standalone Docker CLI; dockerd daemon requires host root/Colima/Docker Desktop.",
    ),
]

DEV_PYTHON_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="uv",
        description="Ultra-fast Python package and project manager",
        source_type="github_release",
        repo="astral-sh/uv",
        asset_patterns={
            "linux-x86_64": r"^uv-x86_64-unknown-linux-musl\.tar\.gz$",
            "linux-arm64": r"^uv-aarch64-unknown-linux-musl\.tar\.gz$",
            "darwin-arm64": r"^uv-aarch64-apple-darwin\.tar\.gz$",
            "darwin-x86_64": r"^uv-x86_64-apple-darwin\.tar\.gz$",
        },
        binaries=["uv", "uvx"],
    ),
    ToolSpec(
        name="python",
        description="Standalone relocatable CPython 3.13/3.14 (python-build-standalone)",
        source_type="github_release",
        repo="astral-sh/python-build-standalone",
        asset_patterns={
            "linux-x86_64": r"^cpython-3\.13\.\d+\+\d+-x86_64-unknown-linux-gnu-install_only_stripped\.tar\.gz$",
            "linux-arm64": r"^cpython-3\.13\.\d+\+\d+-aarch64-unknown-linux-gnu-install_only_stripped\.tar\.gz$",
            "darwin-arm64": r"^cpython-3\.13\.\d+\+\d+-aarch64-apple-darwin-install_only_stripped\.tar\.gz$",
            "darwin-x86_64": r"^cpython-3\.13\.\d+\+\d+-x86_64-apple-darwin-install_only_stripped\.tar\.gz$",
        },
        install_mode="opt",
        subdir="python",
        wrapper_name="python3",
        wrapper_cmd='exec "$DEVBOX_HOME/opt/python/bin/python3" "$@"',
    ),
    ToolSpec(
        name="pipx",
        description="Install and run Python CLI apps in isolated envs (offline wheels)",
        source_type="python_wheel",
        install_mode="wheel",
    ),
    ToolSpec(
        name="glances",
        description="Cross-platform system monitoring tool (offline wheels)",
        source_type="python_wheel",
        install_mode="wheel",
    ),
]

DEV_RUST_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="rust",
        description="Standalone Rust toolchain (rustc, cargo, rustfmt, clippy)",
        source_type="url",
        urls={
            "linux-x86_64": "https://static.rust-lang.org/dist/rust-1.85.1-x86_64-unknown-linux-gnu.tar.gz",
            "linux-arm64": "https://static.rust-lang.org/dist/rust-1.85.1-aarch64-unknown-linux-gnu.tar.gz",
            "darwin-arm64": "https://static.rust-lang.org/dist/rust-1.85.1-aarch64-apple-darwin.tar.gz",
            "darwin-x86_64": "https://static.rust-lang.org/dist/rust-1.85.1-x86_64-apple-darwin.tar.gz",
        },
        install_mode="opt",
        subdir="rust-installer",
        notes="Installed offline via bundled rust install.sh into $DEVBOX_HOME/opt/rust.",
    ),
]

DEV_CPP_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="cmake",
        description="Cross-platform C/C++ build system generator",
        source_type="github_release",
        repo="Kitware/CMake",
        asset_patterns={
            "linux-x86_64": r"^cmake-.*-linux-x86_64\.tar\.gz$",
            "linux-arm64": r"^cmake-.*-linux-aarch64\.tar\.gz$",
            "darwin-arm64": r"^cmake-.*-macos-universal\.tar\.gz$",
            "darwin-x86_64": r"^cmake-.*-macos-universal\.tar\.gz$",
        },
        install_mode="opt",
        subdir="cmake",
        wrapper_name="cmake",
        wrapper_cmd='if [ -x "$DEVBOX_HOME/opt/cmake/CMake.app/Contents/bin/cmake" ]; then exec "$DEVBOX_HOME/opt/cmake/CMake.app/Contents/bin/cmake" "$@"; else exec "$DEVBOX_HOME/opt/cmake/bin/cmake" "$@"; fi',
    ),
    ToolSpec(
        name="ninja",
        description="Small build system with a focus on speed",
        source_type="github_release",
        repo="ninja-build/ninja",
        asset_patterns={
            "linux-x86_64": r"^ninja-linux\.zip$",
            "linux-arm64": r"^ninja-linux-aarch64\.zip$",
            "darwin-arm64": r"^ninja-mac\.zip$",
            "darwin-x86_64": r"^ninja-mac\.zip$",
        },
        binaries=["ninja"],
    ),
    ToolSpec(
        name="meson",
        description="Fast and friendly build system (offline wheel)",
        source_type="python_wheel",
        install_mode="wheel",
    ),
    ToolSpec(
        name="llvm-clang",
        description="LLVM / Clang C & C++ compiler toolchain",
        source_type="github_release",
        repo="llvm/llvm-project",
        asset_patterns={
            "linux-x86_64": r"^LLVM-.*-Linux-X64\.tar\.xz$",
            "linux-arm64": r"^LLVM-.*-Linux-ARM64\.tar\.xz$",
            "darwin-arm64": r"^LLVM-.*-macOS-ARM64\.tar\.xz$",
            "darwin-x86_64": r"^LLVM-.*-macOS-X64\.tar\.xz$",
        },
        install_mode="opt",
        subdir="llvm",
        wrapper_name="clang",
        wrapper_cmd='exec "$DEVBOX_HOME/opt/llvm/bin/clang" "$@"',
        notes="Includes clang, clang++, lld, lldb; relies on host C libraries/headers (glibc/macOS SDK).",
    ),
]

DEV_NVIM_CONFIG_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="nvim-config",
        description="Approved active LazyVim configuration from ~/.config/nvim (no plugins, no dotfiles)",
        source_type="local_copy",
        install_mode="config",
        subdir="nvim",
    ),
]


# =============================================================================
# SUBDIVISION 2: SECURITY
# =============================================================================

SEC_GO_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="go",
        description="Go programming language toolchain (relocatable)",
        source_type="url",
        urls={
            "linux-x86_64": "https://go.dev/dl/go1.24.2.linux-amd64.tar.gz",
            "linux-arm64": "https://go.dev/dl/go1.24.2.linux-arm64.tar.gz",
            "darwin-arm64": "https://go.dev/dl/go1.24.2.darwin-arm64.tar.gz",
            "darwin-x86_64": "https://go.dev/dl/go1.24.2.darwin-amd64.tar.gz",
        },
        install_mode="opt",
        subdir="go",
        wrapper_name="go",
        wrapper_cmd='export GOROOT="$DEVBOX_HOME/opt/go"; exec "$DEVBOX_HOME/opt/go/bin/go" "$@"',
    ),
]

SEC_CLI_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="gobuster",
        description="Directory/file, DNS & vhost busting tool in Go",
        source_type="github_release",
        repo="OJ/gobuster",
        asset_patterns={
            "linux-x86_64": r"^gobuster_Linux_x86_64\.tar\.gz$",
            "linux-arm64": r"^gobuster_Linux_arm64\.tar\.gz$",
            "darwin-arm64": r"^gobuster_Darwin_arm64\.tar\.gz$",
            "darwin-x86_64": r"^gobuster_Darwin_x86_64\.tar\.gz$",
        },
        binaries=["gobuster"],
    ),
    ToolSpec(
        name="sqlmap",
        description="Automatic SQL injection & database takeover tool (pure Python)",
        source_type="git_tarball",
        repo="sqlmapproject/sqlmap",
        install_mode="opt",
        subdir="sqlmap",
        wrapper_name="sqlmap",
        wrapper_cmd='exec "${DEVBOX_PYTHON:-python3}" "$DEVBOX_HOME/opt/sqlmap/sqlmap.py" "$@"',
        local_paths=["/opt/sqlmap", "/usr/share/sqlmap"],
    ),
    ToolSpec(
        name="nikto",
        description="Web server scanner (pure Perl)",
        source_type="git_tarball",
        repo="sullo/nikto",
        install_mode="opt",
        subdir="nikto",
        wrapper_name="nikto",
        wrapper_cmd='exec perl "$DEVBOX_HOME/opt/nikto/program/nikto.pl" "$@"',
        local_paths=["/usr/share/nikto"],
    ),
    ToolSpec(
        name="penelope",
        description="Advanced reverse shell handler (pure Python)",
        source_type="git_tarball",
        repo="brightio/penelope",
        install_mode="opt",
        subdir="penelope",
        wrapper_name="penelope",
        wrapper_cmd='exec "${DEVBOX_PYTHON:-python3}" "$DEVBOX_HOME/opt/penelope/penelope.py" "$@"',
        local_paths=["~/.local/share/pipx/venvs/penelope-shell-handler"],
    ),
    ToolSpec(
        name="htb-terminal",
        description="Hack The Box CLI helper (offline wheel)",
        source_type="python_wheel",
        install_mode="wheel",
    ),
    ToolSpec(
        name="nmap-static",
        description="Portable static nmap + socat + ncat for Linux x86_64",
        source_type="github_release",
        repo="andrew-d/static-binaries",
        asset_patterns={},
        install_mode="bin",
        notes="Built cleanly from upstream source tarballs in GitHub Actions (nmap, socat, hydra, john) for zero-dependency execution.",
    ),
]

SEC_SECLISTS_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="seclists",
        description="Security tester's companion wordlist collection",
        source_type="git_tarball",
        repo="danielmiessler/SecLists",
        install_mode="share",
        subdir="seclists",
        local_paths=["/usr/share/seclists"],
    ),
]

SEC_BURP_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="burpsuite-community",
        description="Burp Suite Community Edition JAR (requires JVM/JRE)",
        source_type="url",
        urls={
            "any": "https://portswigger-cdn.net/burp/releases/download?product=community&type=Jar",
        },
        install_mode="opt",
        subdir="burpsuite",
        wrapper_name="burpsuite",
        wrapper_cmd='exec java -jar "$DEVBOX_HOME/opt/burpsuite/burpsuite_community.jar" "$@"',
        local_paths=["/usr/share/burpsuite"],
    ),
]

SEC_METASPLOIT_TOOLS: List[ToolSpec] = [
    ToolSpec(
        name="metasploit-framework",
        description="Metasploit Framework offline source & vendor bundle",
        source_type="git_tarball",
        repo="rapid7/metasploit-framework",
        install_mode="opt",
        subdir="metasploit-framework",
        wrapper_name="msfconsole",
        wrapper_cmd='cd "$DEVBOX_HOME/opt/metasploit-framework" && exec bundle exec ./msfconsole "$@"',
        notes="Heavy Ruby framework; GitHub Actions packages bundled vendor gems cleanly per OS/arch.",
    ),
]


BUNDLES: Dict[str, BundleSpec] = {
    # --- Subdivision 1: Development ---
    "dev-cli": BundleSpec(
        id="dev-cli",
        subdivision="development",
        title="Dev Core CLI, Editor & Shell",
        description="neovim, oh-my-zsh, tmux, gh, lazygit, rg, fd, fzf, zoxide, bat, eza, lsd, jq, yq, pandoc, btop, btm, duf, bore, gum, fastfetch, 7zz, docker CLI",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="95 MB",
        tools=DEV_CLI_TOOLS,
        post_install_note="Host-native core utilities (git, zsh, curl, wget, rsync, tree, htop, sqlite3, mysql, psql) use your OS defaults if present.",
    ),
    "dev-python": BundleSpec(
        id="dev-python",
        subdivision="development",
        title="Python 3 + uv + pipx + glances",
        description="Relocatable standalone CPython, Astral uv, and offline wheelhouse for pipx & glances",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="55 MB",
        tools=DEV_PYTHON_TOOLS,
    ),
    "dev-rust": BundleSpec(
        id="dev-rust",
        subdivision="development",
        title="Rust Toolchain (rustc + cargo)",
        description="Official offline standalone Rust toolchain (rustc, cargo, rustfmt, clippy)",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="220 MB",
        tools=DEV_RUST_TOOLS,
    ),
    "dev-cpp": BundleSpec(
        id="dev-cpp",
        subdivision="development",
        title="C/C++ Build Toolchain",
        description="cmake, ninja, meson, LLVM/clang (uses host system C libraries/glibc)",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="380 MB",
        tools=DEV_CPP_TOOLS,
        post_install_note="Uses host C libraries (glibc on Linux, Apple SDK on macOS). Also keep host gcc/gdb/make where available.",
    ),
    "dev-nvim-config": BundleSpec(
        id="dev-nvim-config",
        subdivision="development",
        title="Neovim Config (LazyVim)",
        description="Your active ~/.config/nvim Lua configuration only (no plugins, no dotfiles)",
        os_independent=True,
        default_in_subdivision=True,
        approx_size_mb="0.02 MB",
        tools=DEV_NVIM_CONFIG_TOOLS,
        post_install_note="Backs up any existing ~/.config/nvim before installing.",
    ),
    # --- Subdivision 2: Security ---
    "sec-go": BundleSpec(
        id="sec-go",
        subdivision="security",
        title="Go Toolchain (Security)",
        description="Relocatable Go toolchain (go, gofmt) for compiling & running security tooling",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="75 MB",
        tools=SEC_GO_TOOLS,
    ),
    "sec-cli": BundleSpec(
        id="sec-cli",
        subdivision="security",
        title="Core Network & Pentest CLIs",
        description="gobuster, sqlmap, nikto, penelope, htb-terminal + portable nmap, socat, nc, hydra, john",
        os_independent=False,
        default_in_subdivision=True,
        approx_size_mb="45 MB",
        tools=SEC_CLI_TOOLS,
        post_install_note="Raw packet capture (nmap -sS / wireshark) still requires host privileges (sudo or CAP_NET_RAW).",
    ),
    "sec-seclists": BundleSpec(
        id="sec-seclists",
        subdivision="security",
        title="SecLists Wordlists",
        description="Full danielmiessler/SecLists wordlist repository (exports $SECLISTS)",
        os_independent=True,
        default_in_subdivision=False,
        approx_size_mb="520 MB",
        tools=SEC_SECLISTS_TOOLS,
    ),
    "sec-burp": BundleSpec(
        id="sec-burp",
        subdivision="security",
        title="Burp Suite Community",
        description="Burp Suite Community Edition JAR + launcher shim",
        os_independent=True,
        default_in_subdivision=False,
        approx_size_mb="260 MB",
        tools=SEC_BURP_TOOLS,
    ),
    "sec-metasploit": BundleSpec(
        id="sec-metasploit",
        subdivision="security",
        title="Metasploit Framework",
        description="Metasploit Framework offline bundle (msfconsole, msfvenom)",
        os_independent=False,
        default_in_subdivision=False,
        approx_size_mb="210 MB",
        tools=SEC_METASPLOIT_TOOLS,
    ),
}


SUBDIVISIONS: Dict[str, List[str]] = {
    "development": ["dev-cli", "dev-python", "dev-rust", "dev-cpp", "dev-nvim-config"],
    "security": ["sec-go", "sec-cli", "sec-seclists", "sec-burp", "sec-metasploit"],
}
