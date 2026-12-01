#!/bin/bash
# ==============================================================================
# Build macOS .dmg Installer for Home File Analyzer Studio
# ==============================================================================
set -e

APP_NAME="Home File Analyzer Studio"
APP_BUNDLE="dist/${APP_NAME}.app"
OUTPUT_DIR="dist/installer"
DMG_NAME="HomeAnalyzerStudio_macOS.dmg"

echo "=== Building macOS Package for ${APP_NAME} ==="

if [ ! -d "${APP_BUNDLE}" ]; then
  echo "Error: Application bundle not found at ${APP_BUNDLE}"
  echo "Run 'python pack.py' first to build the .app bundle."
  exit 1
fi

mkdir -p "${OUTPUT_DIR}"

# Ad-hoc sign the app bundle
echo "==> Ad-hoc codesigning ${APP_BUNDLE}..."
codesign --force --deep --sign - "${APP_BUNDLE}" 2>/dev/null || true

# Check if create-dmg is installed, otherwise fallback to hdiutil
if command -v create-dmg >/dev/null 2>&1; then
  echo "==> Using create-dmg tool..."
  rm -f "${OUTPUT_DIR}/${DMG_NAME}"
  create-dmg \
    --volname "${APP_NAME}" \
    --window-pos 200 120 \
    --window-size 600 400 \
    --icon-size 100 \
    --icon "${APP_NAME}.app" 150 190 \
    --hide-extension "${APP_NAME}.app" \
    --app-drop-link 450 190 \
    "${OUTPUT_DIR}/${DMG_NAME}" \
    "${APP_BUNDLE}"
else
  echo "==> Using native macOS hdiutil..."
  STAGING_DIR="dist/dmg_staging"
  rm -rf "${STAGING_DIR}"
  mkdir -p "${STAGING_DIR}"
  
  cp -R "${APP_BUNDLE}" "${STAGING_DIR}/"
  ln -s /Applications "${STAGING_DIR}/Applications"
  
  rm -f "${OUTPUT_DIR}/${DMG_NAME}"
  hdiutil create -volname "${APP_NAME}" -srcfolder "${STAGING_DIR}" -ov -format UDZO "${OUTPUT_DIR}/${DMG_NAME}"
  rm -rf "${STAGING_DIR}"
fi

echo "=============================================================================="
echo "Successfully built: ${OUTPUT_DIR}/${DMG_NAME}"
echo "=============================================================================="
