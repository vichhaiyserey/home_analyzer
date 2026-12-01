"""
Home File Analyzer Studio — Master Packaging Script
===================================================
Automates standalone application packaging and installer generation for both
Windows and macOS.

Usage:
    python pack.py                 # Standard build (onedir / app bundle + installer)
    python pack.py --onefile       # Portable single-file executable (.exe on Win)
    python pack.py --clean         # Clean build artifacts first
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
DIST_DIR = ROOT_DIR / "dist"
BUILD_DIR = ROOT_DIR / "build"
ASSETS_DIR = ROOT_DIR / "assets"


def ensure_assets():
    """Ensure icons and favicons are generated."""
    ico = ASSETS_DIR / "icon.ico"
    png = ASSETS_DIR / "icon.png"
    icns = ASSETS_DIR / "icon.icns"
    if not (ico.exists() and png.exists() and icns.exists()):
        print("==> Generating application icons and assets...")
        gen_script = ROOT_DIR / "scripts" / "generate_assets.py"
        subprocess.check_call([sys.executable, str(gen_script)])


def clean_build():
    """Remove previous build and dist directories."""
    print("==> Cleaning previous build artifacts...")
    for folder in [DIST_DIR, BUILD_DIR]:
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)


def check_pyinstaller():
    """Verify PyInstaller is installed."""
    try:
        import PyInstaller
        return True
    except ImportError:
        print("PyInstaller is not installed. Installing it now...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        return True


def find_inno_setup():
    """Find ISCC.exe (Inno Setup Compiler) on Windows."""
    # Check PATH first
    iscc = shutil.which("ISCC.exe") or shutil.which("iscc")
    if iscc:
        return iscc

    # Common Windows installation directories
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return None


def build_pyinstaller(onefile=False):
    """Run PyInstaller build."""
    ensure_assets()
    check_pyinstaller()

    sys_os = platform.system()
    app_name = "Home File Analyzer Studio"

    if onefile:
        print(f"==> Building portable single-file executable for {sys_os}...")
        icon_flag = []
        if sys_os == "Windows" and (ASSETS_DIR / "icon.ico").exists():
            icon_flag = ["--icon", str(ASSETS_DIR / "icon.ico")]
        elif sys_os == "Darwin" and (ASSETS_DIR / "icon.icns").exists():
            icon_flag = ["--icon", str(ASSETS_DIR / "icon.icns")]

        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            app_name,
            *icon_flag,
            "--add-data",
            f"templates{os.pathsep}templates",
            "--add-data",
            f"static{os.pathsep}static",
            "--add-data",
            f"assets{os.pathsep}assets",
            "--hidden-import", "jinja2",
            "--hidden-import", "werkzeug",
            "--hidden-import", "flask",
            "--hidden-import", "tkinter",
            "--hidden-import", "tkinter.filedialog",
            "studio.py",
        ]
    else:
        print(f"==> Building application bundle via studio.spec for {sys_os}...")
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(ROOT_DIR / "studio.spec"),
        ]

    subprocess.check_call(cmd, cwd=str(ROOT_DIR))


def package_windows(onefile=False):
    """Package Windows artifacts (zip and optional Inno Setup installer)."""
    installer_dir = DIST_DIR / "installer"
    installer_dir.mkdir(parents=True, exist_ok=True)

    app_dir = DIST_DIR / "Home File Analyzer Studio"

    if not onefile and app_dir.exists():
        # Create portable ZIP archive
        zip_path = installer_dir / "HomeAnalyzerStudio-Windows-x64-Portable"
        print(f"==> Creating portable ZIP: {zip_path}.zip...")
        shutil.make_archive(str(zip_path), "zip", root_dir=str(DIST_DIR), base_dir="Home File Analyzer Studio")

        # Compile Inno Setup Installer if compiler is available
        iscc = find_inno_setup()
        iss_file = ROOT_DIR / "installer" / "windows" / "setup.iss"
        if iscc and iss_file.exists():
            print("==> Found Inno Setup Compiler. Compiling Windows installer wizard...")
            try:
                subprocess.check_call([iscc, str(iss_file)], cwd=str(ROOT_DIR / "installer" / "windows"))
                print(f"==> Installer generated in: {installer_dir / 'HomeAnalyzerStudio_Setup_x64.exe'}")
            except Exception as exc:
                print(f"Warning: Inno Setup compilation failed: {exc}")
        else:
            print("\n" + "-" * 70)
            print("NOTE: Inno Setup (ISCC.exe) was not detected on this machine.")
            print("Portable standalone application is ready in:")
            print(f"   {app_dir}")
            print(f"   {zip_path}.zip")
            print("\nTo generate a single-file Setup Wizard (.exe), install Inno Setup 6:")
            print("   winget install JRSoftware.InnoSetup")
            print("   or download from https://jrsoftware.org/isdl.php")
            print("Then re-run: python pack.py")
            print("-" * 70)


def package_mac():
    """Package macOS artifacts (.app, .dmg, .zip)."""
    installer_dir = DIST_DIR / "installer"
    installer_dir.mkdir(parents=True, exist_ok=True)

    dmg_script = ROOT_DIR / "installer" / "mac" / "build_dmg.sh"
    if dmg_script.exists():
        os.chmod(str(dmg_script), 0o755)
        print("==> Running macOS DMG builder...")
        subprocess.check_call(["bash", str(dmg_script)], cwd=str(ROOT_DIR))

    # Also make a ZIP of the .app
    app_bundle = DIST_DIR / "Home File Analyzer Studio.app"
    if app_bundle.exists():
        zip_path = installer_dir / "HomeAnalyzerStudio-macOS"
        print(f"==> Creating macOS ZIP: {zip_path}.zip...")
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app_bundle), f"{zip_path}.zip"])


def main():
    parser = argparse.ArgumentParser(description="Pack Home File Analyzer Studio")
    parser.add_argument("--onefile", action="store_true", help="Build single standalone executable file")
    parser.add_argument("--clean", action="store_true", help="Clean build directories before packaging")
    args = parser.parse_args()

    if args.clean:
        clean_build()

    sys_os = platform.system()
    print("=" * 70)
    print(f"Packaging Home File Analyzer Studio for: {sys_os} ({platform.machine()})")
    print("=" * 70)

    build_pyinstaller(onefile=args.onefile)

    if sys_os == "Windows":
        package_windows(onefile=args.onefile)
    elif sys_os == "Darwin":
        package_mac()
    else:
        print(f"Stand-alone build complete in: {DIST_DIR}")

    print("\n" + "=" * 70)
    print("DONE! Check the dist/ folder for your build:")
    for item in DIST_DIR.glob("*"):
        print(f" - {item.name}")
    print("=" * 70)


if __name__ == "__main__":
    main()
