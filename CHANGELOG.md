# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-11-18

### Added
- Interactive storage map with pure-JS squarified treemap and two-ring sunburst
  views, folder/file drill-down, breadcrumbs, and reveal actions.
- Pruned hierarchical tree in scan results for the map views.
- Space-consumer detection for node_modules, Docker images/volumes, package
  caches, browser caches, VMs, Downloads, logs, build artifacts, and system
  locations.
- Risk grouping: Reclaimable, Review first, and Risky / keep, with per-category
  notes, totals, top paths, and reveal buttons. Nothing is auto-deleted.
- Last-accessed date collection, sorting, and filtering.
- Extended file filters: category, minimum size, modified age, access age, and
  duplicate status, plus file-type sorting and duplicate badges.
- Larger capped file index covering the largest, newest, oldest-accessed, and
  stale-heavy files.

### Changed
- "Skip hidden & system folders" is now "Skip system clutter (keep caches)";
  known cache/package/Docker/VM folders are still scanned by default.
- CSV export now includes consumer groups and the indexed file list.

## [1.1.0] - 2026-11-08

### Added
- Feature to delete selected files directly with UI confirmation modal (`/delete` endpoint).
- Multi-file selection support with floating action toolbar showing total count & size.
- Sample screenshot for Windows platform (`samples/sample-windows.jpeg`).
- Folder breakdown: top-level folder sizes, largest folders, and click-to-drill-down.
- Category grouping (Images, Video, Audio, Documents, Archives, Code, Other) for the storage bar.
- Duplicate file detection with wasted-space totals (optional).
- Async background scans with live progress and cancellation.
- Result filters and sorting by name, size, or date.
- "Open / reveal" action for files and folders.
- JSON and CSV report export.
- Configurable stale-file threshold (days).

### Fixed
- Windows shortcut chips no longer emit broken inline JavaScript paths.

## [1.0.0] - 2026-07-25

### Added
- Storage breakdown by file type.
- Largest files list.
- Recently changed files overview.
- Old & heavy files identification (untouched for 1+ year).
- Smart exclusions filter for hidden & system directories.
- Cross-platform support (macOS, Windows, Linux).
- One-page Flask local web UI.
- Open-source licensing (MIT) and community governance documents.
