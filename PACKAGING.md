# Packaging Guide — Home File Analyzer Studio

This document explains how **Home File Analyzer Studio** works, how to run it locally, and how to pack it into fully standalone, native installers for **Windows** and **macOS**.

---

## 1. What is Studio Mode?

Studio Mode transforms Home File Analyzer from a terminal-bound script into a **full desktop application experience**:

- **Auto-Opens Browser**: Double-clicking the application starts the local server and automatically launches your default web browser to the Studio interface.
- **Console-less Execution**: On Windows and macOS, the app runs as a native windowed process without annoying black command-prompt / terminal windows.
- **Native Folder Browser**: A **"Browse..."** button opens the native OS folder picker (`FolderBrowserDialog` on Windows, native folder chooser on macOS), eliminating manual path typing.
- **Dynamic Port Allocation**: Defaults to `5050`, but if occupied, automatically detects and binds the next available port (`5051`, `5052`...), ensuring it never fails to start.
- **Graceful Shutdown**: Click **"Quit Studio"** right in the browser header to cleanly stop the background server process.
- **High-Res Branding**: Native `.ico` for Windows taskbar and explorer, `.icns` for macOS dock and Finder, and browser `favicon.ico`.

---

## 2. Quick Local Run

To run in Studio Mode from source:

```bash
# Windows
python studio.py

# macOS / Linux
python3 studio.py
```

The browser will automatically open at `http://127.0.0.1:5050`.

### Command Line Options

- `--port <number>`: Force a specific port (e.g. `python studio.py --port 8080`).
- `--no-browser`: Start the server without automatically launching the web browser.
- `--host <ip>`: Bind to a custom interface (default: `127.0.0.1`).

---

## 3. One-Click Packaging (`pack.py`)

Run the master packaging script:

```bash
# Windows (PowerShell or CMD)
python pack.py

# macOS
python3 pack.py
```

### What `pack.py` Does:

1. **Asset Verification**: Automatically generates or validates high-resolution icons (`assets/icon.ico`, `assets/icon.icns`, `assets/icon.png`, `static/favicon.ico`).
2. **PyInstaller Compilation**: Uses [studio.spec](file:///studio.spec) to bundle Python, Flask, Jinja2, templates, and static assets into a standalone distribution.
3. **Platform-Specific Installer Output**:
   - **On Windows**:
     - Produces `dist/Home File Analyzer Studio/Home File Analyzer Studio.exe` (no Python needed).
     - Generates `dist/installer/HomeAnalyzerStudio-Windows-x64-Portable.zip`.
     - Automatically invokes **Inno Setup** (if installed) to generate `dist/installer/HomeAnalyzerStudio_Setup_x64.exe` (full Windows installation wizard with desktop shortcut, Start Menu shortcut, and uninstaller).
   - **On macOS**:
     - Produces `dist/Home File Analyzer Studio.app`.
     - Automatically creates a drag-and-drop disk image installer: `dist/installer/HomeAnalyzerStudio_macOS.dmg`.
     - Generates `dist/installer/HomeAnalyzerStudio-macOS.zip`.

### Single-File Portable Executable (`--onefile`)

To package everything into a single `.exe` file without an installation folder:

```bash
python pack.py --onefile
```

The resulting executable will be placed in `dist/Home File Analyzer Studio.exe`.

---

## 4. Windows Installer Details (Inno Setup)

The Windows installer is defined in [installer/windows/setup.iss](file:///installer/windows/setup.iss).

### Features:
- Installs to `%LOCALAPPDATA%\Programs\Home File Analyzer Studio` (no admin rights required) or `Program Files`.
- Adds Start Menu shortcut and optional Desktop icon.
- Uninstaller registered in Windows Settings / Control Panel.
- Automatically launches the app after installation finishes.

### Building manually:
If you have Inno Setup 6 installed:
```cmd
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\windows\setup.iss
```

To install Inno Setup:
```powershell
winget install JRSoftware.InnoSetup
# or
choco install innosetup
```

---

## 5. macOS Installer Details (.dmg & .app)

The macOS installer builder is located at [installer/mac/build_dmg.sh](file:///installer/mac/build_dmg.sh).

### Features:
- Creates a native macOS `.app` bundle with high-DPI retina display support.
- Ad-hoc code signing for local execution.
- Generates a `.dmg` with a drag-and-drop symlink to `/Applications`.

### Building on macOS:
```bash
python3 pack.py
# or directly:
bash installer/mac/build_dmg.sh
```

---

## 6. Automated GitHub Actions CI/CD (Windows + macOS)

The workflow [.github/workflows/build-installers.yml](file:///.github/workflows/build-installers.yml) provides automated cross-compilation:

- **Builds on `windows-latest`**:
  - Compiles with PyInstaller.
  - Installs Inno Setup and compiles `HomeAnalyzerStudio_Setup_x64.exe`.
  - Generates `HomeAnalyzerStudio-Windows-x64-Portable.zip`.
- **Builds on `macos-latest`**:
  - Compiles `Home File Analyzer Studio.app`.
  - Builds `HomeAnalyzerStudio_macOS.dmg` and `.zip`.
- **Release Automation**:
  - Pushing a version tag (e.g. `git tag v1.0.0 && git push origin v1.0.0`) automatically publishes a GitHub Release with all Windows and macOS installer binaries attached.
  - Can also be triggered manually anytime via the GitHub Actions UI (**"Run workflow"**).
