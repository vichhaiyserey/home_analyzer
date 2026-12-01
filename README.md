# Home File Analyzer

A one-page local tool for seeing where your disk space is going on **Windows,
macOS, or Linux** — from any shell (bash, zsh, PowerShell, Command Prompt, Git
Bash, etc.). Point it at a folder, get an interactive treemap/sunburst you can
drill into, a storage breakdown by file type, the largest files, the most
recently changed files, files that haven't been touched in a year+, duplicate
groups, and the usual space hogs (node_modules, Docker, package/browser caches,
VMs, Downloads, logs, and build artifacts) split into reclaimable versus risky.

Everything runs locally in Flask — nothing is uploaded anywhere.

![Home File Analyzer UI](samples/sample-macos.jpeg)

## Setup

**macOS / Linux (bash, zsh, Fish, etc.):**

```bash
cd home-file-analyzer
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**

```powershell
cd home-file-analyzer
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Windows (Command Prompt):**

```cmd
cd home-file-analyzer
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
```

**Git Bash (Windows):**

```bash
cd home-file-analyzer
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt
```

## Run

### Option A: Studio Mode (Recommended Desktop Experience)

Studio Mode starts the local server in the background and **automatically opens your default web browser** to the Studio interface with a native folder chooser and graceful shutdown controls:

```bash
# Windows
python studio.py

# macOS / Linux
python3 studio.py
```

### Option B: CLI / Server Mode

```bash
python3 analyzer.py
```

The app auto-detects your OS, shell, and home folder, automatically allocating an available port if 5050 is in use.

---

## Standalone Desktop Installers (Windows & macOS)

Home File Analyzer can be packaged into **fully standalone native installers** (no Python or pip needed):

- **Windows**: `HomeAnalyzerStudio_Setup_x64.exe` (Inno Setup wizard with Desktop/Start Menu shortcuts) or portable `.zip`.
- **macOS**: `HomeAnalyzerStudio_macOS.dmg` (drag-and-drop to `/Applications`) or `.app.zip`.

### Build Installers Locally:

```bash
python pack.py
```

- To build a single-file portable `.exe`: `python pack.py --onefile`
- See [PACKAGING.md](file:///PACKAGING.md) for full instructions, Inno Setup integration, and the automated GitHub Actions CI/CD matrix.

---

## Path Input

The tool accepts paths in multiple formats — use whatever's natural for your OS:

**macOS / Linux:**
- `~/Downloads` (tilde expansion)
- `/Users/you/Documents`
- `./some/relative/path`

**Windows:**
- `C:\Users\YourName\Downloads` (backslashes)
- `C:/Users/YourName/Downloads` (forward slashes also work)
- `~/Downloads` (tilde expansion)
- `.\relative\path`

Shortcuts (Home, Downloads, Documents, Desktop) appear at the top and work
cross-platform.

## Features

- **Interactive storage map** — a zoomable treemap or sunburst with drill-down
  from drive to folder to file. Click a folder to enter it, use the breadcrumb
  to go back, or select an item for its path and reveal action.
- **Space consumers** — automatically finds `node_modules`, Docker images and
  volumes, package-manager caches, browser caches, virtual machines, Downloads,
  logs, and build artifacts.
- **Reclaimable vs risky space** — consumer groups are split into **Reclaimable**
  (caches/logs), **Review first** (build output, active project dependencies), and
  **Risky / keep** (Downloads, VMs, Docker volumes, system files). Nothing is
  deleted by the app, and risky groups are never auto-selected.
- **Folder breakdown** — top-level folder sizes plus the largest folders
  anywhere in the tree. Click any folder to drill into it.
- **Storage breakdown by category** — Images, Video, Audio, Documents,
  Archives, Code, and Other, with an optional per-extension table.
- **Filter & sort files** — by size, modification age, file type/category,
  last-accessed date, and duplicate status. Search matches names, paths,
  categories, and extensions.
- **Old & heavy** — files untouched for a configurable number of days
  (default 365 — candidates for cleanup).
- **Duplicate finder** — groups identical files (1 MB+) and marks duplicates in
  the file list and CSV export. Optional, since it hashes files.
- **Async scans with progress and cancel** — large folders no longer freeze the
  page; watch the file count tick up or stop it mid-scan.
- **Open / reveal** — jump to a file or folder in Explorer, Finder, or your
  file manager.
- **Export** — download the report as JSON or CSV.
- **Smarter exclusions** — skips hidden system clutter and `.git` by default, but
  still enters cache, package, Docker, and VM folders so their space can be
  measured.

## Notes

- Works cross-platform: Windows, macOS, Linux.
- Works cross-shell: PowerShell, Command Prompt, bash, zsh, Fish, Git Bash, etc.
  — auto-detects your environment.
- With "Skip system clutter" on, most hidden folders and `.git` are skipped, but
  known cache/package/Docker/VM folders are still scanned on purpose. Uncheck it
  to include absolutely everything.
- Large folders (100k+ files) take a little longer; the page stays responsive
  and shows live progress while scanning. The file list is capped to the top
  few thousand by size, modification date, access date, and staleness; the
  treemap is pruned to stay responsive.
- Duplicate detection hashes files of 1 MB or larger and stops after a safety
  cap; very large libraries may show partial duplicate results.
- Last-accessed dates depend on the OS and filesystem. Some systems disable
  access-time updates (for example, Linux mounts with `noatime`), so use access
  filters as a hint rather than a guarantee.
- Nothing is uploaded or sent anywhere — it only reads file metadata (names,
  sizes, modified/accessed dates) from folders you choose, on your own machine.
- To stop the server, go back to the terminal and press `Ctrl+C`.

## Contributing

Contributions are welcome! Please check out [CONTRIBUTING.md](CONTRIBUTING.md) for details on how to get started, submit pull requests, or report issues. Please also adhere to our [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

