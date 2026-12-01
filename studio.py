"""
Home File Analyzer — Studio Mode Entrypoint
===========================================
Runs Home File Analyzer in standalone desktop "Studio" mode:
1. Allocates an available local port (starting at 5050).
2. Spawns the web server.
3. Automatically opens the user's default browser to the Studio interface.
4. Provides desktop integration (taskbar icon, graceful shutdown, native folder picker).

Can be run directly via:
    python studio.py

Or packaged via PyInstaller into a standalone Windows/macOS desktop application.
"""

import argparse
import os
import platform
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

# Set AppUserModelID on Windows for clean taskbar grouping and custom icon
if sys.platform == "win32":
    try:
        import ctypes
        app_id = "homeanalyzer.studio.desktop.1_0"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass

# Import the configured Flask app from analyzer
from analyzer import app, PLATFORM, SHELL, HOME_FOLDER, find_free_port, open_browser_when_ready


def main():
    parser = argparse.ArgumentParser(description="Home File Analyzer — Studio Mode")
    parser.add_argument("--port", type=int, default=None, help="Port to run Studio server on (default: auto-detect from 5050)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind (default: 127.0.0.1)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically launch the web browser")
    args = parser.parse_args()

    port = args.port or find_free_port(5050)
    url = f"http://{args.host}:{port}"

    # Print studio banner if running in a console/terminal
    print("\n" + "=" * 62)
    print("        HOME FILE ANALYZER — STUDIO MODE")
    print("=" * 62)
    print(f"  OS / Platform :  {PLATFORM['os']} ({platform.machine()})")
    print(f"  Shell / Env   :  {SHELL}")
    print(f"  Home Folder   :  {HOME_FOLDER}")
    print(f"  Studio URL    :  {url}")
    print("=" * 62)
    print("  Status        :  Running locally. Auto-opening browser...")
    print("  To exit       :  Press Ctrl+C or click 'Quit Studio' in UI.\n")

    # Launch browser opener in background thread
    if not args.no_browser:
        t = threading.Thread(target=open_browser_when_ready, args=(port,), daemon=True)
        t.start()

    try:
        app.run(host=args.host, port=port, debug=False, threaded=True)
    except (KeyboardInterrupt, SystemExit):
        print("\nStudio stopped. Bye!")


if __name__ == "__main__":
    main()
