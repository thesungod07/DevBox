#!/usr/bin/env python3
"""devbox packager — builds self-contained .tar.gz bundles for GitHub Releases + Pages.

Usage examples:
  # List all subdivisions & bundles
  python3 builder/build.py --list

  # Build lightweight local bundles with ZERO internet (nvim config + local host scripts)
  python3 builder/build.py --bundles dev-nvim-config --targets any --from-local --update-docs

  # Build portable upstream bundles for Linux x86_64 (in CI or locally with internet)
  python3 builder/build.py --bundles dev-cli,dev-python,sec-go,sec-cli --targets linux-x86_64 --repo USER/devbox --release-tag v1.0.0 --update-docs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from catalog import BUNDLES, SUBDIVISIONS, TARGETS, BundleSpec, ToolSpec

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIGS_DIR = ROOT_DIR / "configs"
DOCS_DIR = ROOT_DIR / "docs"
CACHE_DIR = ROOT_DIR / ".build-cache"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def human_size(num_bytes: int) -> str:
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{num_bytes} B"


def http_get_json(url: str) -> dict:
    headers = {
        "User-Agent": "devbox-builder/1.0",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"    [download] {url}")
    headers = {"User-Agent": "devbox-builder/1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as out:
        shutil.copyfileobj(resp, out, length=1024 * 1024)
    tmp.replace(dest)
    return dest


def resolve_github_asset(repo: str, pattern: str) -> Optional[Tuple[str, str, str]]:
    """Return (tag_name, asset_name, download_url) for latest GitHub release matching regex."""
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        release = http_get_json(api_url)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            # Some repos only publish prereleases or tagged releases
            releases = http_get_json(f"https://api.github.com/repos/{repo}/releases?per_page=10")
            if not releases:
                return None
            release = releases[0]
        else:
            raise
    rx = re.compile(pattern, re.IGNORECASE)
    tag = release.get("tag_name", "latest")
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if rx.search(name):
            return tag, name, asset["browser_download_url"]
    return None


def make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def extract_archive(archive_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = archive_path.name.lower()
    if name.endswith((".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz", ".tbz2")):
        with tarfile.open(archive_path, "r:*") as tf:
            tf.extractall(dest_dir, filter="data")
    elif name.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(dest_dir)
    else:
        # Raw single binary (e.g., jq-linux-amd64, yq_linux_amd64, tmux.appimage)
        shutil.copy2(archive_path, dest_dir / archive_path.name)


def strip_single_top_dir(extracted_dir: Path) -> Path:
    entries = [p for p in extracted_dir.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extracted_dir


def write_wrapper(stage_bin: Path, name: str, cmd: str) -> None:
    stage_bin.mkdir(parents=True, exist_ok=True)
    wrapper = stage_bin / name
    wrapper.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'DEVBOX_HOME="${DEVBOX_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"\n'
        'if [ -x "$DEVBOX_HOME/opt/python/bin/python3" ]; then\n'
        '  DEVBOX_PYTHON="$DEVBOX_HOME/opt/python/bin/python3"\n'
        "fi\n"
        f"{cmd}\n",
        encoding="utf-8",
    )
    make_executable(wrapper)


def find_and_copy_binaries(search_root: Path, binary_names: List[str], stage_bin: Path) -> List[str]:
    found: List[str] = []
    stage_bin.mkdir(parents=True, exist_ok=True)
    all_files = [p for p in search_root.rglob("*") if p.is_file()]
    for bname in binary_names:
        candidates = [p for p in all_files if p.name == bname]
        if not candidates:
            # Handle raw single-binary downloads like jq-linux-amd64 or tmux.appimage
            candidates = [
                p
                for p in all_files
                if p.name.startswith(bname) and not p.name.endswith((".1", ".md", ".txt", ".json", ".sh", ".zsh", ".fish"))
            ]
        if candidates:
            # Prefer files inside a bin/ folder if multiple exist
            candidates.sort(key=lambda p: (0 if "bin" in p.parts else 1, len(p.parts)))
            src = candidates[0]
            dst = stage_bin / bname
            shutil.copy2(src, dst)
            make_executable(dst)
            found.append(bname)
    return found


def package_local_copy(tool: ToolSpec, stage_dir: Path) -> Optional[dict]:
    src = CONFIGS_DIR / tool.subdir
    if not src.exists():
        print(f"    [warn] missing local config dir: {src}")
        return None
    dst = stage_dir / "configs" / tool.subdir
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    file_count = sum(1 for p in dst.rglob("*") if p.is_file())
    return {"name": tool.name, "version": "local-snapshot", "files": file_count, "mode": "config"}


def package_local_host_fallback(tool: ToolSpec, stage_dir: Path) -> Optional[dict]:
    """Copy pure-script/OS-independent tool directly from local host when --from-local is set."""
    for raw_path in tool.local_paths:
        src = Path(os.path.expanduser(raw_path))
        if not src.exists():
            continue
        target_root = stage_dir / ("share" if tool.install_mode == "share" else "opt") / (tool.subdir or tool.name)
        target_root.parent.mkdir(parents=True, exist_ok=True)

        def _ignore(directory: str, names: List[str]) -> List[str]:
            return [n for n in names if n in (".git", "__pycache__", ".pytest_cache")]

        if src.is_dir():
            shutil.copytree(src, target_root, ignore=_ignore, dirs_exist_ok=True)
        else:
            target_root.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target_root / src.name)
        if tool.wrapper_name and tool.wrapper_cmd:
            write_wrapper(stage_dir / "bin", tool.wrapper_name, tool.wrapper_cmd)
        return {"name": tool.name, "version": "host-snapshot", "mode": tool.install_mode}
    return None


def package_python_wheel(tool: ToolSpec, target: str, stage_dir: Path, from_local: bool) -> Optional[dict]:
    if from_local:
        print(f"    [skip-local] {tool.name} (offline wheel download requires internet or CI)")
        return None
    wheels_dir = stage_dir / "wheels" / tool.name
    wheels_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pip", "download", "--dest", str(wheels_dir)]
    platform_map = {
        "linux-x86_64": ["manylinux2014_x86_64", "linux_x86_64"],
        "linux-arm64": ["manylinux2014_aarch64", "linux_aarch64"],
        "darwin-arm64": ["macosx_11_0_arm64", "macosx_12_0_arm64", "macosx_14_0_arm64"],
        "darwin-x86_64": ["macosx_10_15_x86_64", "macosx_11_0_x86_64"],
    }
    if target in platform_map:
        cmd.extend(["--only-binary=:all:", "--python-version", "3.13"])
        for plat in platform_map[target]:
            cmd.extend(["--platform", plat])
    cmd.append(tool.name)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and target in platform_map:
        # Fallback to plain sdist/wheel download if strict binary wheel is unavailable
        res = subprocess.run(
            [sys.executable, "-m", "pip", "download", "--dest", str(wheels_dir), tool.name],
            capture_output=True,
            text=True,
        )
    if res.returncode != 0:
        print(f"    [warn] pip download failed for {tool.name}: {res.stderr.strip()[:200]}")
        return None
    count = len(list(wheels_dir.glob("*")))
    return {"name": tool.name, "version": "wheelhouse", "wheels": count, "mode": "wheel"}


def stage_tool(tool: ToolSpec, target: str, stage_dir: Path, from_local: bool) -> Optional[dict]:
    if tool.source_type == "local_copy":
        return package_local_copy(tool, stage_dir)

    if tool.source_type == "python_wheel":
        return package_python_wheel(tool, target, stage_dir, from_local)

    if from_local:
        if tool.local_paths:
            return package_local_host_fallback(tool, stage_dir)
        print(f"    [skip-local] {tool.name} (remote upstream tarball; built in CI or without --from-local)")
        return None

    # Resolve remote URL
    url: Optional[str] = None
    version = "latest"
    cache_name = f"{tool.name}-{target}"

    if tool.source_type == "github_release":
        pattern = tool.asset_patterns.get(target) or tool.asset_patterns.get("any")
        if not pattern:
            print(f"    [skip] {tool.name} has no upstream release pattern for {target}")
            return None
        resolved = resolve_github_asset(tool.repo, pattern)
        if not resolved:
            print(f"    [warn] no matching asset for {tool.name} ({tool.repo}) on {target}")
            return None
        version, asset_name, url = resolved
        cache_name = f"{tool.name}-{version}-{asset_name}"
    elif tool.source_type == "url":
        url = tool.urls.get(target) or tool.urls.get("any")
        if not url:
            print(f"    [skip] {tool.name} has no URL for {target}")
            return None
        leaf = url.split("?")[0].rstrip("/").split("/")[-1]
        if not leaf or leaf == "download":
            leaf = f"{tool.name}.jar" if "burp" in tool.name else f"{tool.name}.tar.gz"
        cache_name = f"{tool.name}-{target}-{leaf}"
    elif tool.source_type == "git_tarball":
        url = f"https://api.github.com/repos/{tool.repo}/tarball"
        cache_name = f"{tool.name}-head.tar.gz"
    else:
        return None

    cached = CACHE_DIR / cache_name
    download_file(url, cached)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if tool.install_mode == "bin":
            extract_archive(cached, tmp_path)
            found = find_and_copy_binaries(tmp_path, tool.binaries, stage_dir / "bin")
            if not found:
                print(f"    [warn] expected binaries {tool.binaries} not found in {cached.name}")
                return None
            return {"name": tool.name, "version": version, "binaries": found, "mode": "bin"}

        if tool.install_mode in ("opt", "share"):
            sub = tool.subdir or tool.name
            dest = stage_dir / tool.install_mode / sub
            dest.parent.mkdir(parents=True, exist_ok=True)
            if cached.name.endswith(".jar"):
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cached, dest / "burpsuite_community.jar")
            else:
                extract_archive(cached, tmp_path)
                content_root = strip_single_top_dir(tmp_path)
                shutil.copytree(content_root, dest, dirs_exist_ok=True, symlinks=True)
            if tool.wrapper_name and tool.wrapper_cmd:
                write_wrapper(stage_dir / "bin", tool.wrapper_name, tool.wrapper_cmd)
            return {"name": tool.name, "version": version, "mode": tool.install_mode, "subdir": sub}

    return None


def create_tar_gz(source_dir: Path, out_file: Path) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out_file, "w:gz", compresslevel=6) as tf:
        for item in sorted(source_dir.rglob("*")):
            arcname = item.relative_to(source_dir)
            tf.add(item, arcname=str(arcname), recursive=False)


def build_bundle(
    bundle: BundleSpec,
    target: str,
    out_dir: Path,
    from_local: bool,
) -> Optional[dict]:
    effective_target = "any" if bundle.os_independent else target
    archive_name = f"devbox-{bundle.id}-{effective_target}.tar.gz"
    archive_path = out_dir / archive_name

    print(f"\n==> Building [{bundle.subdivision}] {bundle.id} ({effective_target})")
    with tempfile.TemporaryDirectory(prefix=f"devbox-{bundle.id}-") as tmp:
        stage_dir = Path(tmp)
        packaged_tools: List[dict] = []

        for tool in bundle.tools:
            try:
                info = stage_tool(tool, effective_target, stage_dir, from_local=from_local)
                if info:
                    packaged_tools.append(info)
                    print(f"    [ok] {tool.name} ({info.get('version', 'ok')})")
            except Exception as exc:
                print(f"    [error] {tool.name}: {exc}")

        if not packaged_tools:
            print(f"    [skip] No tools staged for {bundle.id} ({effective_target})")
            return None

        meta = {
            "bundle_id": bundle.id,
            "subdivision": bundle.subdivision,
            "title": bundle.title,
            "target": effective_target,
            "built_at": datetime.now(timezone.utc).isoformat(),
            "tools": packaged_tools,
        }
        (stage_dir / "BUNDLE_META.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

        create_tar_gz(stage_dir, archive_path)

    size_bytes = archive_path.stat().st_size
    digest = sha256_file(archive_path)
    print(f"    [archive] {archive_path.name} ({human_size(size_bytes)}, sha256={digest[:16]}...)")
    return {
        "bundle_id": bundle.id,
        "target": effective_target,
        "filename": archive_name,
        "size_bytes": size_bytes,
        "size_human": human_size(size_bytes),
        "sha256": digest,
        "tools": packaged_tools,
    }


def detect_git_repo_slug() -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(ROOT_DIR), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=False,
        )
        url = res.stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", url)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "YOUR_USERNAME/devbox"


def write_docs_manifest(
    built_artifacts: List[dict],
    repo_slug: str,
    release_tag: str,
    pages_hosted_files: Optional[List[str]] = None,
) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = DOCS_DIR / "manifest.json"
    existing_assets: Dict[str, Dict[str, dict]] = {}

    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            for bid, bdata in old.get("bundles", {}).items():
                existing_assets[bid] = bdata.get("assets", {})
        except Exception:
            pass

    for art in built_artifacts:
        bid = art["bundle_id"]
        target = art["target"]
        fname = art["filename"]
        if pages_hosted_files and fname in pages_hosted_files:
            url = f"bundles/{fname}"
            hosted_on = "pages"
        else:
            url = f"https://github.com/{repo_slug}/releases/download/{release_tag}/{fname}"
            hosted_on = "releases"
        existing_assets.setdefault(bid, {})[target] = {
            "filename": fname,
            "url": url,
            "hosted_on": hosted_on,
            "size_bytes": art["size_bytes"],
            "size_human": art["size_human"],
            "sha256": art["sha256"],
            "tools_included": [t["name"] for t in art["tools"]],
        }

    manifest = {
        "schema_version": 1,
        "repo": repo_slug,
        "release_tag": release_tag,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "subdivisions": {
            "development": {
                "title": "1. Development",
                "flag": "--dev",
                "description": "Editor, shell, modern CLI, Python/uv, Rust, C/C++ build tools, and Neovim config",
                "bundles": SUBDIVISIONS["development"],
            },
            "security": {
                "title": "2. Security",
                "flag": "--sec",
                "description": "Go toolchain, network & pentest CLIs, SecLists, Burp Suite, and Metasploit",
                "bundles": SUBDIVISIONS["security"],
            },
        },
        "bundles": {},
    }

    sha_lines: List[str] = []
    for bid, spec in BUNDLES.items():
        assets = existing_assets.get(bid, {})
        manifest["bundles"][bid] = {
            "id": spec.id,
            "subdivision": spec.subdivision,
            "title": spec.title,
            "description": spec.description,
            "os_independent": spec.os_independent,
            "default_in_subdivision": spec.default_in_subdivision,
            "approx_size_mb": spec.approx_size_mb,
            "post_install_note": spec.post_install_note,
            "tool_list": [t.name for t in spec.tools],
            "assets": assets,
        }
        for _t, a in sorted(assets.items()):
            sha_lines.append(f"{a['sha256']}  {a['filename']}")

    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (DOCS_DIR / "SHA256SUMS").write_text("\n".join(sorted(set(sha_lines))) + ("\n" if sha_lines else ""), encoding="utf-8")
    print(f"\n==> Updated {manifest_path} and {DOCS_DIR / 'SHA256SUMS'}")


def expand_bundle_selection(raw: str) -> List[str]:
    selected: List[str] = []
    for token in [t.strip() for t in raw.split(",") if t.strip()]:
        if token == "all":
            selected.extend(BUNDLES.keys())
        elif token in ("dev", "development"):
            selected.extend(SUBDIVISIONS["development"])
        elif token in ("sec", "security"):
            selected.extend(SUBDIVISIONS["security"])
        elif token in BUNDLES:
            selected.append(token)
        else:
            raise SystemExit(f"Unknown bundle or subdivision: {token}")
    # Preserve order, deduplicate
    return list(dict.fromkeys(selected))


def print_catalog() -> None:
    for sub_key, label in (("development", "1. DEVELOPMENT (--dev)"), ("security", "2. SECURITY (--sec)")):
        print(f"\n=== {label} ===")
        for bid in SUBDIVISIONS[sub_key]:
            b = BUNDLES[bid]
            arch = "any (OS-independent)" if b.os_independent else "linux-x86_64, darwin-arm64, darwin-x86_64"
            default_tag = "default" if b.default_in_subdivision else "opt-in"
            print(f"  {b.id:<18} [{default_tag:<7}] ~{b.approx_size_mb:<8} ({arch})")
            print(f"      {b.description}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build offline devbox .tar.gz bundles")
    parser.add_argument("--list", action="store_true", help="List all subdivisions and bundles")
    parser.add_argument("--bundles", default="all", help="Comma-separated bundle IDs or dev/sec/all")
    parser.add_argument("--targets", default="linux-x86_64", help="Comma-separated targets: linux-x86_64,darwin-arm64,darwin-x86_64,any")
    parser.add_argument("--output-dir", default=str(ROOT_DIR / "dist"), help="Output directory for .tar.gz archives")
    parser.add_argument("--repo", default="", help="GitHub repo slug (OWNER/REPO)")
    parser.add_argument("--release-tag", default="v1.0.0", help="GitHub Release tag for download URLs")
    parser.add_argument("--from-local", action="store_true", help="Offline local build (uses local configs & host script snapshots only)")
    parser.add_argument("--copy-small-to-pages", action="store_true", help="Copy tiny bundles (<5 MB) into docs/bundles/ for direct GitHub Pages hosting")
    parser.add_argument("--update-docs", action="store_true", help="Update docs/manifest.json and docs/SHA256SUMS")
    args = parser.parse_args()

    if args.list:
        print_catalog()
        return

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_ids = expand_bundle_selection(args.bundles)
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    built: List[dict] = []
    seen_os_indep = set()
    for bid in bundle_ids:
        spec = BUNDLES[bid]
        if spec.os_independent:
            if bid in seen_os_indep:
                continue
            seen_os_indep.add(bid)
            res = build_bundle(spec, "any", out_dir, from_local=args.from_local)
            if res:
                built.append(res)
        else:
            for t in targets:
                if t == "any":
                    continue
                if t not in TARGETS:
                    raise SystemExit(f"Unsupported target: {t}. Choose from {', '.join(TARGETS)}")
                res = build_bundle(spec, t, out_dir, from_local=args.from_local)
                if res:
                    built.append(res)

    pages_files: List[str] = []
    if args.copy_small_to_pages:
        pages_bundles_dir = DOCS_DIR / "bundles"
        pages_bundles_dir.mkdir(parents=True, exist_ok=True)
        for art in built:
            if art["size_bytes"] <= 5 * 1024 * 1024:
                shutil.copy2(out_dir / art["filename"], pages_bundles_dir / art["filename"])
                pages_files.append(art["filename"])

    if args.update_docs:
        repo_slug = args.repo or detect_git_repo_slug()
        write_docs_manifest(built, repo_slug, args.release_tag, pages_hosted_files=pages_files)

    print(f"\nDone! Built {len(built)} bundle(s) in {out_dir}")


if __name__ == "__main__":
    main()
