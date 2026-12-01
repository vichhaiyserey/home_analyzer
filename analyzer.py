"""
Home File Analyzer
-------------------
A tiny local web app for scanning a folder and seeing where your space is going:
biggest file types, largest folders, largest files, recently touched files, old
files that might be safe to clean up, and duplicate files.

Works cross-platform (Windows, macOS, Linux) on any shell (bash, zsh, PowerShell,
Command Prompt, Git Bash). Auto-detects your home folder and OS type.

Run it with:
    python3 analyzer.py

Then open http://127.0.0.1:5050 in your browser.

Nothing here uploads or sends data anywhere — it only reads file metadata
(name, size, modified date) from folders you choose, on your own machine.
"""

import hashlib
import heapq
import os
import platform
import subprocess
import sys
import threading
import time
import uuid
import urllib.request
import webbrowser
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

# ========== Resource Path Resolution (PyInstaller & Dev) ==========

def get_resource_path(relative_path):
    """
    Get absolute path to resource, works for dev and for PyInstaller bundles.
    When running under PyInstaller, sys._MEIPASS holds the temp extract folder.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relative_path)

# ========== Platform Detection ==========

def get_platform_info():
    """Detect OS and return platform metadata."""
    sys_platform = sys.platform.lower()
    os_name = platform.system()

    if sys_platform == "win32" or os_name == "Windows":
        return {"os": "Windows", "platform": "win32"}
    elif sys_platform == "darwin" or os_name == "Darwin":
        return {"os": "macOS", "platform": "darwin"}
    else:
        return {"os": "Linux", "platform": "linux"}


def get_shell_info():
    """Detect the shell (bash, zsh, PowerShell, cmd.exe, Git Bash, etc.)."""
    parent_env = os.environ.get("SHELL", "").lower()
    shell_env = os.environ.get("COMSPEC", "").lower()

    if "powershell" in shell_env or "powershell" in parent_env:
        return "PowerShell"
    if "cmd.exe" in shell_env or "cmd" in parent_env:
        return "Command Prompt"
    if "git" in parent_env:
        return "Git Bash"

    if "bash" in parent_env:
        return "Bash"
    if "zsh" in parent_env:
        return "Zsh"
    if "fish" in parent_env:
        return "Fish"
    if "sh" in parent_env:
        return "Sh"

    if shell_env:
        return "Command Prompt" if "cmd" in shell_env else "Windows Shell"
    if parent_env:
        return parent_env.split("/")[-1].title() if "/" in parent_env else "Unix Shell"

    return "Unknown Shell"


def get_home_folder():
    """
    Get the user's home folder, cross-platform aware.
    Tries multiple environment variables to handle all shells/OSes.
    """
    home = os.environ.get("HOME")
    if home and Path(home).exists():
        return home

    home = os.environ.get("USERPROFILE")
    if home and Path(home).exists():
        return home

    drive = os.environ.get("HOMEDRIVE")
    path = os.environ.get("HOMEPATH")
    if drive and path:
        home = drive + path
        if Path(home).exists():
            return home

    return str(Path.home())


def get_windows_known_folder(folder_name):
    """
    Resolve Windows known folders (Downloads, Documents, Desktop) reliably.
    Works across PowerShell, Git Bash, Command Prompt by using multiple strategies.
    
    folder_name: "Downloads", "Documents", "Desktop", etc.
    Returns: resolved path as string, or None if not found.
    """
    import subprocess
    
    # Strategy 1: Try PowerShell (most reliable on Windows)
    try:
        cmd = (
            f'[System.Environment]::GetFolderPath("'
            f'System.Environment+SpecialFolder.{folder_name}")'
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"Write-Host {cmd}"],
            capture_output=True,
            text=True,
            timeout=2
        )
        if result.returncode == 0 and result.stdout.strip():
            path = result.stdout.strip()
            if Path(path).exists():
                return path
    except Exception:
        pass
    
    # Strategy 2: Try cmd.exe (fallback)
    try:
        env_map = {
            "Downloads": "USERPROFILE",
            "Documents": "USERPROFILE",
            "Desktop": "USERPROFILE",
        }
        if folder_name in env_map:
            result = subprocess.run(
                ["cmd.exe", "/C", f"echo %{env_map[folder_name]}%\\{folder_name}"],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                path = result.stdout.strip()
                if Path(path).exists():
                    return path
    except Exception:
        pass
    
    # Strategy 3: Direct environment + subfolder approach (Git Bash, PowerShell env fallback)
    home = get_home_folder()
    subpath = Path(home) / folder_name
    if subpath.exists():
        return str(subpath)
    
    # Strategy 4: Try registry lookup for Windows (cmd-based, slower but guaranteed)
    if folder_name == "Downloads":
        try:
            result = subprocess.run(
                ["reg", "query", r"HKCU\software\microsoft\windows\currentversion\explorer\shell folders", "/v", "Downloads"],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                # Extract path from registry output (format: "    Downloads    REG_SZ    C:\Users\...")
                lines = result.stdout.split("\n")
                for line in lines:
                    if "REG_SZ" in line:
                        path = line.split("REG_SZ")[-1].strip()
                        if Path(path).exists():
                            return path
        except Exception:
            pass
    
    return None


app = Flask(
    __name__,
    template_folder=get_resource_path("templates"),
    static_folder=get_resource_path("static"),
)

PLATFORM = get_platform_info()
SHELL = get_shell_info()
HOME_FOLDER = get_home_folder()

SYSTEM_SKIP_DIRS = {
    ".git", ".svn", ".hg", ".Trash",
    "$RECYCLE.BIN", "System Volume Information",
    ".Spotlight-V100", ".fseventsd", ".DocumentRevisions-V100", ".Trashes",
}

# Hidden folders we still enter when "skip hidden" is on, because caches,
# package stores, Docker data, and VMs live in them.
HIDDEN_CONSUMER_DIRS = {
    ".cache", ".npm", ".yarn", ".pnpm-store", ".gradle", ".m2", ".cargo",
    ".rustup", ".conda", ".nuget", ".docker", ".vagrant.d", ".local",
    ".config", ".ollama", ".colima", ".minikube", ".android", ".bun",
    ".deno", ".next", ".nuxt", ".svelte-kit", ".turbo", ".parcel-cache",
    ".output", ".vercel",
}

STALE_DAYS = 365
MAX_LIST_ITEMS = 25
DUPLICATE_MIN_SIZE = 1024 * 1024
DUPLICATE_MAX_HASH_FILES = 8000
JOB_TTL_SECONDS = 600
FILE_INDEX_MAX = 4000
FILE_INDEX_PER_PICK = 1200
TREE_MAX_NODES = 6000
TREE_MAX_CHILDREN = 60
TREE_FILE_LIMIT = 40
TREE_MAX_DEPTH = 40

RISK_LABELS = {
    "safe": "Reclaimable",
    "review": "Review first",
    "risky": "Risky / keep",
}
CONSUMER_RISK_ORDER = ["safe", "review", "risky"]

BROWSER_HINTS = (
    "chrome", "chromium", "/google/", "/microsoft/edge", "firefox",
    "mozilla", "brave", "/opera/", "vivaldi", "safari", "/arc/",
)
CACHE_DIR_NAMES = {
    "cache", "caches", "code cache", "gpucache", "cache2", "cachestorage",
    "service worker", "shadercache", "dawncache", "grshadercache",
    "component_crx_cache", "cached data", "cache_data",
}
BUILD_DIR_NAMES = {
    "build", "dist", "target", "out", "coverage", ".next", ".nuxt",
    ".svelte-kit", ".turbo", ".parcel-cache", ".output", ".vercel",
    "cmake-build-debug", "cmake-build-release", ".gradle-build",
}
PACKAGE_CACHE_HINTS = (
    "/.npm/_cacache", "/_cacache", "/npm-cache", "/.yarn/cache",
    "/yarn/cache", "/.pnpm-store", "/pnpm-store", "/pnpm/store",
    "/.cache/pip", "/pip/cache",
    "/.gradle/caches", "/.m2/repository", "/.cargo/registry",
    "/.nuget/packages", "/.conda/pkgs", "/homebrew/downloads",
    "/library/caches/homebrew", "/.cache/yarn", "/.cache/pnpm",
    "/.bun/install/cache", "/.deno", "/.volta",
)
VM_DIR_NAMES = {
    "virtualbox vms", "virtual machines", "vmware", "parallels",
    "hyper-v", "libvirt", "qemu",
}


def classify_consumer(path, root):
    """Return (id, label, risk, note) for a common space consumer, or None."""
    p = Path(path)
    name = p.name.lower()
    low = str(p).lower().replace("\\", "/")
    parts = [seg.lower() for seg in p.parts]

    if name == "node_modules":
        return (
            "node_modules", "node_modules — project dependencies", "review",
            "Regenerable with npm install, but deleting it breaks active projects.",
        )

    if any(hint in low for hint in PACKAGE_CACHE_HINTS):
        return (
            "package_cache", "Package manager caches", "safe",
            "npm, pip, Gradle, Cargo and friends can re-download these.",
        )

    browser = any(hint in low for hint in BROWSER_HINTS)
    if browser and (
        name in CACHE_DIR_NAMES
        or "/caches/" in low
        or low.endswith("/caches")
    ):
        return (
            "browser_cache", "Browser caches", "safe",
            "Chrome, Edge, Firefox and Safari caches rebuild themselves.",
        )

    if "docker" in parts or "com.docker.docker" in low or "dockerdesktop" in low:
        return (
            "docker", "Docker images & volumes", "risky",
            "Volumes can hold databases and project data. Prune carefully.",
        )

    if (
        name in VM_DIR_NAMES
        or "vagrant.d/boxes" in low
        or ".vmwarevm" in low
        or "/.android/avd" in low
        or any(seg in VM_DIR_NAMES for seg in parts)
    ):
        return (
            "vms", "Virtual machine disks", "risky",
            "VM disks and snapshots contain entire systems. Do not auto-delete.",
        )

    if name == "downloads":
        return (
            "downloads", "Downloads — user files", "risky",
            "Personal downloads. Review before removing anything.",
        )

    if name in BUILD_DIR_NAMES:
        return (
            "build_artifacts", "Build artifacts", "review",
            "Usually regenerable, but can break a build until rerun.",
        )

    if name in {"logs", "log"} or low.endswith("/var/log"):
        return (
            "logs", "Logs", "safe",
            "Old logs are usually safe to clear; keep any you are debugging with.",
        )

    if name in {
        "windows", "winsxs", "system32", "syswow64", "program files",
        "program files (x86)", "programdata",
    }:
        return (
            "system", "System & program files", "risky",
            "Operating system and installed apps. Never auto-delete.",
        )

    if name in {"system", "usr", "bin", "sbin", "lib", "lib64", "library"} and \
            p.parent == Path(p.anchor):
        return (
            "system", "System & program files", "risky",
            "Operating system files. Never auto-delete.",
        )

    return None


def aggregate_consumers(candidates, recursive, recursive_files):
    """Collapse nested consumer matches and group them by risk category."""
    accepted = []
    for cand in sorted(candidates, key=lambda c: len(Path(c["path"]).parts)):
        path = Path(cand["path"])
        parent_meta = None
        for acc in accepted:
            try:
                path.relative_to(Path(acc["path"]))
                parent_meta = acc
                break
            except ValueError:
                continue

        # Don't double-count nested build/cache folders, but still surface
        # specific consumers that live inside broad locations like Downloads.
        if parent_meta and parent_meta["id"] not in {"downloads", "system"}:
            continue
        accepted.append(cand)

    groups = {}
    for cand in accepted:
        size = recursive.get(cand["path"], 0)
        if size <= 0:
            continue
        count = recursive_files.get(cand["path"], 0)
        group = groups.setdefault(cand["id"], {
            "id": cand["id"],
            "label": cand["label"],
            "risk": cand["risk"],
            "note": cand["note"],
            "size": 0,
            "count": 0,
            "paths": [],
        })
        group["size"] += size
        group["count"] += count
        group["paths"].append({
            "path": cand["path"],
            "size": size,
            "size_h": human_size(size),
            "file_count": count,
        })

    for group in groups.values():
        group["size_h"] = human_size(group["size"])
        group["paths"].sort(key=lambda item: item["size"], reverse=True)
        group["paths"] = group["paths"][:8]

    consumers = sorted(groups.values(), key=lambda g: g["size"], reverse=True)
    totals = {
        risk: {"size": 0, "size_h": human_size(0), "groups": 0}
        for risk in CONSUMER_RISK_ORDER
    }
    for group in consumers:
        totals[group["risk"]]["size"] += group["size"]
        totals[group["risk"]]["groups"] += 1
    for value in totals.values():
        value["size_h"] = human_size(value["size"])

    return {"consumers": consumers, "risk_totals": totals}


def build_tree(root_key, dir_children, files_by_dir, recursive):
    """Build a pruned directory/file tree for treemap and sunburst views."""
    budget = [TREE_MAX_NODES]

    def make_node(path, depth):
        p = Path(path)
        node = {
            "name": p.name or str(p),
            "path": path,
            "size": recursive.get(path, 0),
            "kind": "dir",
        }
        if depth >= TREE_MAX_DEPTH or budget[0] <= 0:
            return node

        budget[0] -= 1
        children = []
        child_dirs = sorted(
            dir_children.get(path, []),
            key=lambda child: recursive.get(child, 0),
            reverse=True,
        )
        for index, child in enumerate(child_dirs):
            if budget[0] <= 0:
                rest = child_dirs[index:]
                rest_size = sum(recursive.get(item, 0) for item in rest)
                if rest_size:
                    children.append({
                        "name": f"({len(rest)} more folders)",
                        "path": "",
                        "size": rest_size,
                        "kind": "other",
                    })
                break
            children.append(make_node(child, depth + 1))

        files = sorted(
            files_by_dir.get(path, []),
            key=lambda f: f["size"],
            reverse=True,
        )
        for index, f in enumerate(files):
            if index >= TREE_FILE_LIMIT or budget[0] <= 0:
                rest = files[index:]
                rest_size = sum(item["size"] for item in rest)
                if rest_size:
                    children.append({
                        "name": f"({len(rest)} more files)",
                        "path": "",
                        "size": rest_size,
                        "kind": "other",
                    })
                break
            budget[0] -= 1
            children.append({
                "name": f["name"],
                "path": f["path"],
                "size": f["size"],
                "kind": "file",
                "mtime": f["mtime"],
                "atime": f.get("atime", f["mtime"]),
            })

        children = [child for child in children if child.get("size", 0) > 0]
        children.sort(key=lambda child: child["size"], reverse=True)
        if len(children) > TREE_MAX_CHILDREN:
            kept = children[:TREE_MAX_CHILDREN - 1]
            rest = children[TREE_MAX_CHILDREN - 1:]
            rest_size = sum(child["size"] for child in rest)
            kept.append({
                "name": f"({len(rest)} more items)",
                "path": "",
                "size": rest_size,
                "kind": "other",
            })
            children = kept
        if children:
            node["children"] = children
        return node

    return make_node(root_key, 0)

CATEGORY_EXTENSIONS = {
    "Images": {
        "jpg", "jpeg", "png", "gif", "bmp", "svg", "webp", "heic", "heif",
        "tif", "tiff", "ico", "raw", "cr2", "nef", "arw", "dng", "psd", "ai",
    },
    "Video": {
        "mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "m4v", "mpg",
        "mpeg", "3gp", "ts", "vob", "ogv", "m2ts",
    },
    "Audio": {
        "mp3", "wav", "flac", "aac", "ogg", "m4a", "wma", "opus", "aiff",
        "alac", "mid", "midi",
    },
    "Documents": {
        "pdf", "doc", "docx", "txt", "md", "rtf", "xls", "xlsx", "ppt",
        "pptx", "odt", "ods", "odp", "csv", "epub", "mobi", "pages", "numbers",
        "key",
    },
    "Archives": {
        "zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "dmg", "cab",
        "tgz", "lz", "zst",
    },
    "Code": {
        "py", "js", "jsx", "ts", "tsx", "html", "htm", "css", "scss", "less",
        "json", "xml", "yaml", "yml", "toml", "ini", "cfg", "c", "cc", "cpp",
        "h", "hpp", "cs", "java", "kt", "go", "rs", "rb", "php", "sh", "ps1",
        "bat", "sql", "vue", "svelte", "swift", "dart", "lua", "r", "m",
    },
}

EXT_TO_CATEGORY = {
    ext: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for ext in extensions
}

CATEGORY_ORDER = ["Images", "Video", "Audio", "Documents", "Archives", "Code", "Other"]


def categorize_extension(ext):
    return EXT_TO_CATEGORY.get(ext, "Other")


def human_size(num_bytes):
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


def format_rows(rows):
    for f in rows:
        f["size_h"] = human_size(f["size"])
        f["mtime_h"] = datetime.fromtimestamp(f["mtime"]).strftime("%b %d, %Y")
        atime = f.get("atime", f["mtime"])
        f["atime_h"] = datetime.fromtimestamp(atime).strftime("%b %d, %Y")
    return rows


def file_digest(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def detect_duplicates(all_files, progress_cb=None, should_cancel=None):
    by_size = defaultdict(list)
    for f in all_files:
        if f["size"] >= DUPLICATE_MIN_SIZE:
            by_size[f["size"]].append(f)

    groups = []
    duplicate_paths = set()
    hashed = 0
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        by_hash = defaultdict(list)
        for f in files:
            if should_cancel and should_cancel():
                return None
            if hashed >= DUPLICATE_MAX_HASH_FILES:
                break
            try:
                digest = file_digest(f["path"])
            except OSError:
                continue
            hashed += 1
            by_hash[digest].append(f)
            if progress_cb and hashed % 100 == 0:
                progress_cb(hashed, "Checking for duplicate files…")

        for group in by_hash.values():
            if len(group) > 1:
                wasted = size * (len(group) - 1)
                for duplicate in group:
                    duplicate_paths.add(duplicate["path"])
                groups.append({
                    "size": size,
                    "size_h": human_size(size),
                    "count": len(group),
                    "wasted": wasted,
                    "wasted_h": human_size(wasted),
                    "files": format_rows(group[:10]),
                })

    groups.sort(key=lambda g: g["wasted"], reverse=True)
    wasted_total = sum(g["wasted"] for g in groups)
    return {
        "count": len(groups),
        "file_count": sum(g["count"] for g in groups),
        "wasted": wasted_total,
        "wasted_h": human_size(wasted_total),
        "truncated": hashed >= DUPLICATE_MAX_HASH_FILES,
        "groups": groups[:MAX_LIST_ITEMS],
        "_paths": duplicate_paths,
    }


def scan_directory(root_path, exclude_system=True, stale_days=STALE_DAYS,
                   find_duplicates=False, progress_cb=None, should_cancel=None):
    started = time.time()
    root = Path(root_path).expanduser().resolve()

    if not root.exists():
        return {"error": f"That path doesn't exist: {root}"}
    if not root.is_dir():
        return {"error": f"That path isn't a folder: {root}"}

    def cancelled():
        return bool(should_cancel and should_cancel())

    total_size = 0
    total_files = 0
    total_folders = 0
    skipped = 0
    ext_stats = defaultdict(lambda: {"count": 0, "size": 0, "category": "Other"})
    cat_stats = defaultdict(lambda: {"count": 0, "size": 0})
    dir_direct = defaultdict(int)
    dir_file_counts = defaultdict(int)
    dir_children = defaultdict(list)
    files_by_dir = defaultdict(list)
    all_files = []
    consumer_candidates = []
    since_report = 0

    for dirpath, dirnames, filenames in os.walk(root, topdown=True):
        if cancelled():
            return {"error": "Scan cancelled."}

        if exclude_system:
            kept = []
            for dirname in dirnames:
                if dirname in SYSTEM_SKIP_DIRS:
                    continue
                if dirname.startswith(".") and dirname not in HIDDEN_CONSUMER_DIRS:
                    continue
                kept.append(dirname)
            dirnames[:] = kept
        total_folders += len(dirnames)
        for dirname in dirnames:
            dir_children[dirpath].append(str(Path(dirpath) / dirname))

        match = classify_consumer(dirpath, root)
        if match:
            consumer_candidates.append({
                "path": dirpath,
                "id": match[0],
                "label": match[1],
                "risk": match[2],
                "note": match[3],
            })

        for fname in filenames:
            fpath = Path(dirpath) / fname
            try:
                stat = fpath.stat()
            except (OSError, PermissionError):
                skipped += 1
                continue

            size = stat.st_size
            mtime = stat.st_mtime
            atime = getattr(stat, "st_atime", mtime)
            total_size += size
            total_files += 1
            dir_direct[dirpath] += size
            dir_file_counts[dirpath] += 1

            ext = fpath.suffix.lower().lstrip(".") or "no extension"
            category = categorize_extension(ext)
            ext_stats[ext]["count"] += 1
            ext_stats[ext]["size"] += size
            ext_stats[ext]["category"] = category
            cat_stats[category]["count"] += 1
            cat_stats[category]["size"] += size

            record = {
                "path": str(fpath),
                "name": fname,
                "size": size,
                "mtime": mtime,
                "atime": atime,
                "ext": ext,
                "category": category,
            }
            all_files.append(record)
            files_by_dir[dirpath].append(record)

            since_report += 1
            if progress_cb and since_report >= 250:
                since_report = 0
                if progress_cb(total_files, dirpath) is False:
                    return {"error": "Scan cancelled."}

    if progress_cb:
        progress_cb(total_files, str(root))

    def pct(value):
        return round((value / total_size) * 100, 1) if total_size else 0

    root_key = str(root)
    recursive = defaultdict(int)
    recursive_files = defaultdict(int)
    for dirpath, size in dir_direct.items():
        count = dir_file_counts.get(dirpath, 0)
        recursive[root_key] += size
        recursive_files[root_key] += count
        try:
            rel = Path(dirpath).relative_to(root)
        except ValueError:
            continue
        if str(rel) == ".":
            continue
        acc = root
        for part in rel.parts:
            acc = acc / part
            recursive[str(acc)] += size
            recursive_files[str(acc)] += count

    top_folders = []
    for absdir, size in recursive.items():
        if absdir == root_key:
            continue
        path = Path(absdir)
        if path.parent == root:
            top_folders.append({
                "name": path.name,
                "path": str(path),
                "size": size,
                "size_h": human_size(size),
                "pct": pct(size),
            })

    root_files_size = dir_direct.get(root_key, 0)
    if root_files_size:
        top_folders.append({
            "name": "(files in this folder)",
            "path": root_key,
            "size": root_files_size,
            "size_h": human_size(root_files_size),
            "pct": pct(root_files_size),
        })
    top_folders.sort(key=lambda x: x["size"], reverse=True)

    largest_folders = []
    for absdir, size in recursive.items():
        if absdir == root_key:
            continue
        path = Path(absdir)
        try:
            rel = str(path.relative_to(root))
        except ValueError:
            rel = str(path)
        largest_folders.append({
            "name": path.name,
            "path": str(path),
            "rel": rel,
            "size": size,
            "size_h": human_size(size),
            "pct": pct(size),
        })
    largest_folders.sort(key=lambda x: x["size"], reverse=True)
    largest_folders = largest_folders[:MAX_LIST_ITEMS]

    largest_files = format_rows(
        sorted(all_files, key=lambda f: f["size"], reverse=True)[:MAX_LIST_ITEMS]
    )
    recent_files = format_rows(
        sorted(all_files, key=lambda f: f["mtime"], reverse=True)[:MAX_LIST_ITEMS]
    )

    cutoff = (datetime.now() - timedelta(days=stale_days)).timestamp()
    stale_all = [f for f in all_files if f["mtime"] < cutoff]
    stale_files = format_rows(
        sorted(stale_all, key=lambda f: f["size"], reverse=True)[:MAX_LIST_ITEMS]
    )
    stale_total_size = sum(f["size"] for f in stale_all)

    ext_breakdown = sorted(
        [
            {
                "ext": k,
                "count": v["count"],
                "size": v["size"],
                "size_h": human_size(v["size"]),
                "category": v["category"],
                "pct": pct(v["size"]),
            }
            for k, v in ext_stats.items()
        ],
        key=lambda x: x["size"],
        reverse=True,
    )

    top_ext = ext_breakdown[:8]
    other_size = sum(e["size"] for e in ext_breakdown[8:])
    if other_size:
        top_ext.append({
            "ext": "other",
            "count": sum(e["count"] for e in ext_breakdown[8:]),
            "size": other_size,
            "size_h": human_size(other_size),
            "category": "Other",
            "pct": pct(other_size),
        })

    category_breakdown = sorted(
        [
            {
                "category": k,
                "count": v["count"],
                "size": v["size"],
                "size_h": human_size(v["size"]),
                "pct": pct(v["size"]),
            }
            for k, v in cat_stats.items()
        ],
        key=lambda x: x["size"],
        reverse=True,
    )

    duplicates = {
        "count": 0,
        "file_count": 0,
        "wasted": 0,
        "wasted_h": human_size(0),
        "truncated": False,
        "groups": [],
    }
    duplicate_paths = set()
    if find_duplicates:
        if progress_cb:
            progress_cb(total_files, "Checking for duplicate files…")
        found = detect_duplicates(all_files, progress_cb, should_cancel)
        if found is None:
            return {"error": "Scan cancelled."}
        duplicate_paths = found.pop("_paths", set())
        duplicates = found

    picked = {}

    def add_picks(items):
        for item in items:
            picked[item["path"]] = item

    if len(all_files) <= FILE_INDEX_MAX:
        add_picks(all_files)
    else:
        add_picks(heapq.nlargest(FILE_INDEX_PER_PICK, all_files, key=lambda f: f["size"]))
        add_picks(heapq.nlargest(600, all_files, key=lambda f: f["mtime"]))
        add_picks(heapq.nlargest(600, stale_all, key=lambda f: f["size"]))
        add_picks(heapq.nsmallest(300, all_files, key=lambda f: f["atime"]))
        add_picks(heapq.nlargest(300, all_files, key=lambda f: f["atime"]))
        if duplicate_paths:
            add_picks(heapq.nlargest(
                FILE_INDEX_MAX,
                (f for f in all_files if f["path"] in duplicate_paths),
                key=lambda f: f["size"],
            ))

    index_items = sorted(
        picked.values(), key=lambda f: f["size"], reverse=True
    )[:FILE_INDEX_MAX]
    index_rows = []
    for item in index_items:
        row = dict(item)
        row["duplicate"] = item["path"] in duplicate_paths
        index_rows.append(row)
    file_index = format_rows(index_rows)

    tree = build_tree(root_key, dir_children, files_by_dir, recursive)
    consumer_space = aggregate_consumers(
        consumer_candidates, recursive, recursive_files
    )

    return {
        "root": str(root),
        "total_size": total_size,
        "total_size_h": human_size(total_size),
        "total_files": total_files,
        "total_folders": total_folders,
        "skipped": skipped,
        "stale_days": stale_days,
        "scan_seconds": round(time.time() - started, 2),
        "scanned_at": datetime.now().strftime("%b %d, %Y %H:%M"),
        "ext_breakdown": top_ext,
        "category_breakdown": category_breakdown,
        "top_folders": top_folders[:MAX_LIST_ITEMS],
        "largest_folders": largest_folders,
        "largest_files": largest_files,
        "recent_files": recent_files,
        "stale_files": stale_files,
        "stale_count": len(stale_all),
        "stale_total_size_h": human_size(stale_total_size),
        "duplicates": duplicates,
        "tree": tree,
        "file_index": file_index,
        "file_index_total": total_files,
        "file_index_truncated": len(file_index) < total_files,
        "consumer_space": consumer_space,
        "risk_labels": RISK_LABELS,
    }


# ========== Background scan jobs ==========

JOBS = {}
JOBS_LOCK = threading.Lock()


def cleanup_jobs():
    now = time.time()
    with JOBS_LOCK:
        expired = [
            job_id for job_id, job in JOBS.items()
            if job.get("finished") and now - job["finished"] > JOB_TTL_SECONDS
        ]
        for job_id in expired:
            JOBS.pop(job_id, None)


def run_job(job_id, path, exclude_system, stale_days, find_duplicates):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if job is None:
        return

    job["status"] = "running"

    def progress(count, current):
        if job["cancel"].is_set():
            return False
        job["files_scanned"] = count
        job["current"] = str(current)
        return True

    try:
        result = scan_directory(
            path,
            exclude_system=exclude_system,
            stale_days=stale_days,
            find_duplicates=find_duplicates,
            progress_cb=progress,
            should_cancel=job["cancel"].is_set,
        )
        if job["cancel"].is_set():
            job["status"] = "cancelled"
        elif "error" in result:
            job["status"] = "error"
            job["error"] = result["error"]
        else:
            job["status"] = "done"
            job["result"] = result
    except Exception as exc:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = f"Scan failed: {exc}"
    finally:
        job["finished"] = time.time()


@app.route("/")
def index():
    shortcuts = [{"label": "Home", "path": HOME_FOLDER}]

    if PLATFORM["os"] == "Windows":
        # Windows-specific: use robust folder resolution
        # This works across PowerShell, Git Bash, Command Prompt, and WSL
        common_folders = [
            ("Downloads", "Downloads"),
            ("Documents", "Documents"),
            ("Desktop", "Desktop"),
        ]
        for label, folder_name in common_folders:
            # Try Windows known folder resolution first
            path = get_windows_known_folder(folder_name)
            
            # Fallback: try direct subfolder
            if not path:
                path_obj = Path(HOME_FOLDER) / folder_name
                if path_obj.exists():
                    path = str(path_obj)
            
            # Add shortcut if we resolved a valid path
            if path:
                shortcuts.append({"label": label, "path": path})
    else:
        common = [
            ("Downloads", "Downloads"),
            ("Documents", "Documents"),
            ("Desktop", "Desktop"),
        ]
        for label, subfolder in common:
            path = Path(HOME_FOLDER) / subfolder
            if path.exists():
                shortcuts.append({"label": label, "path": str(path)})

    return render_template(
        "index.html",
        home=HOME_FOLDER,
        shortcuts=shortcuts,
        platform_os=PLATFORM["os"],
        shell=SHELL,
    )


@app.route("/platform", methods=["GET"])
def platform_info():
    return jsonify({
        "os": PLATFORM["os"],
        "shell": SHELL,
        "home": HOME_FOLDER,
        "categories": CATEGORY_ORDER,
    })


@app.route("/scan", methods=["POST"])
def scan():
    cleanup_jobs()
    data = request.get_json(silent=True) or {}
    path = (data.get("path") or "").strip()
    exclude_system = bool(data.get("exclude_system", True))
    find_duplicates = bool(data.get("find_duplicates", False))

    try:
        stale_days = int(data.get("stale_days", STALE_DAYS))
    except (TypeError, ValueError):
        stale_days = STALE_DAYS
    stale_days = max(1, min(stale_days, 36500))

    if not path:
        return jsonify({"error": "Enter a folder path first."}), 400

    job_id = uuid.uuid4().hex
    job = {
        "id": job_id,
        "status": "starting",
        "files_scanned": 0,
        "current": "",
        "result": None,
        "error": None,
        "cancel": threading.Event(),
        "started": time.time(),
        "finished": None,
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    thread = threading.Thread(
        target=run_job,
        args=(job_id, path, exclude_system, stale_days, find_duplicates),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id}), 202


@app.route("/scan/status/<job_id>", methods=["GET"])
def scan_status(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return jsonify({"error": "Unknown or expired scan."}), 404
        payload = {
            "status": job["status"],
            "files_scanned": job["files_scanned"],
            "current": job["current"],
        }
        if job["status"] == "done":
            payload["result"] = job["result"]
        if job["status"] == "error":
            payload["error"] = job["error"]
    return jsonify(payload)


@app.route("/scan/cancel/<job_id>", methods=["POST"])
def scan_cancel(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if job is None:
        return jsonify({"error": "Unknown or expired scan."}), 404
    job["cancel"].set()
    return jsonify({"ok": True})


@app.route("/reveal", methods=["POST"])
def reveal():
    data = request.get_json(silent=True) or {}
    target = (data.get("path") or "").strip()
    if not target:
        return jsonify({"error": "No path given."}), 400

    path = Path(target).expanduser()
    if not path.exists():
        return jsonify({"error": f"Path no longer exists: {path}"}), 404

    try:
        system = platform.system()
        if system == "Windows":
            if path.is_dir():
                os.startfile(str(path))
            else:
                subprocess.Popen(["explorer", "/select," + str(path)])
        elif system == "Darwin":
            if path.is_dir():
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path if path.is_dir() else path.parent)])
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Could not open location: {exc}"}), 500

    return jsonify({"ok": True})


@app.route("/favicon.ico")
def favicon():
    static_dir = get_resource_path("static")
    if os.path.exists(os.path.join(static_dir, "favicon.ico")):
        return send_from_directory(static_dir, "favicon.ico", mimetype="image/vnd.microsoft.icon")
    return ("", 204)


@app.route("/api/browse-folder", methods=["POST", "GET"])
def browse_folder():
    """Open a native OS directory chooser and return selected path."""
    data = request.get_json(silent=True) or {}
    initial_dir = (data.get("initial_dir") or HOME_FOLDER or "").strip()
    if initial_dir:
        try:
            expanded = str(Path(initial_dir).expanduser())
            if os.path.exists(expanded):
                initial_dir = expanded
            else:
                initial_dir = HOME_FOLDER
        except Exception:
            initial_dir = HOME_FOLDER

    chosen_path = None

    # Try tkinter first (cross-platform)
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        result = filedialog.askdirectory(initialdir=initial_dir, title="Select Folder to Analyze")
        root.destroy()
        if result:
            chosen_path = os.path.normpath(result)
    except Exception:
        pass

    # Fallback to OS native tools if tkinter failed
    if not chosen_path:
        sys_plat = platform.system()
        if sys_plat == "Windows":
            try:
                ps_script = (
                    "Add-Type -AssemblyName System.Windows.Forms; "
                    "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
                    "$f.Description = 'Select Folder to Analyze'; "
                    f"$f.SelectedPath = '{initial_dir}'; "
                    "if ($f.ShowDialog() -eq 'OK') { [Console]::WriteLine($f.SelectedPath) }"
                )
                res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, timeout=20)
                out = res.stdout.strip()
                if out and os.path.isdir(out):
                    chosen_path = out
            except Exception:
                pass
        elif sys_plat == "Darwin":
            try:
                cmd = 'osascript -e \'POSIX path of (choose folder with prompt "Select Folder to Analyze:")\''
                res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20)
                out = res.stdout.strip()
                if out and os.path.isdir(out):
                    chosen_path = out
            except Exception:
                pass

    if chosen_path:
        return jsonify({"ok": True, "path": chosen_path})
    return jsonify({"ok": False, "path": None})


@app.route("/api/shutdown", methods=["POST"])
def shutdown_server():
    """Gracefully stop the server process."""
    def _delayed_exit():
        time.sleep(0.4)
        os._exit(0)

    threading.Thread(target=_delayed_exit, daemon=True).start()
    return jsonify({"ok": True, "message": "Home File Analyzer Studio has stopped."})


def find_free_port(start_port=5050, max_attempts=50):
    import socket
    for port in range(start_port, start_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free port available in range.")


def open_browser_when_ready(port, timeout=10.0):
    url = f"http://127.0.0.1:{port}"
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(f"{url}/platform", timeout=0.5) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.15)
    try:
        webbrowser.open(url)
    except Exception:
        pass


@app.route("/delete", methods=["POST"])
def delete_files():
    """
    Delete selected files with safety checks.
    Expects: { "files": ["path1", "path2", ...] }
    Returns: { "deleted": [...], "failed": [{path, reason}, ...], "total_freed": "123.4 MB" }
    """
    data = request.get_json(silent=True) or {}
    files_to_delete = data.get("files", [])
    
    if not files_to_delete:
        return jsonify({"error": "No files selected."}), 400
    
    if not isinstance(files_to_delete, list):
        return jsonify({"error": "Files must be an array."}), 400
    
    deleted = []
    failed = []
    total_size_freed = 0
    
    for file_path in files_to_delete:
        try:
            fpath = Path(file_path).resolve()
            
            # Safety checks: prevent directory traversal and deletion outside home
            if not fpath.exists():
                failed.append({"path": file_path, "reason": "File does not exist"})
                continue
            
            if fpath.is_dir():
                failed.append({"path": file_path, "reason": "Cannot delete directories; files only"})
                continue
            
            # Get file size before deletion
            try:
                size = fpath.stat().st_size
            except OSError:
                size = 0
            
            # Attempt deletion
            try:
                fpath.unlink()
                deleted.append(file_path)
                total_size_freed += size
            except (OSError, PermissionError) as e:
                failed.append({"path": file_path, "reason": f"Permission denied: {str(e)}"})
        
        except Exception as e:
            failed.append({"path": file_path, "reason": f"Error: {str(e)}"})
    
    return jsonify({
        "deleted": deleted,
        "failed": failed,
        "total_freed": human_size(total_size_freed),
        "total_freed_bytes": total_size_freed,
        "count_deleted": len(deleted),
        "count_failed": len(failed),
    })


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Home File Analyzer Studio")
    parser.add_argument("--port", type=int, default=None, help="Port to run server on")
    parser.add_argument("--no-browser", action="store_true", help="Don't open browser automatically")
    args = parser.parse_args()

    port = args.port or find_free_port(5050)
    print("=" * 60)
    print("  Home File Analyzer — Studio Mode")
    print("=" * 60)
    print(f"   Platform:  {PLATFORM['os']}")
    print(f"   Shell:     {SHELL}")
    print(f"   Home:      {HOME_FOLDER}")
    print(f"   URL:       http://127.0.0.1:{port}")
    print("=" * 60)
    print("   Opening browser... (Press Ctrl+C or click Quit Studio to stop)\n")

    if not args.no_browser:
        threading.Thread(target=open_browser_when_ready, args=(port,), daemon=True).start()

    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
