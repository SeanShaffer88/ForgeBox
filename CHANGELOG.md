# Changelog

## Unreleased
- Use only catalog-declared launch files, with explicit selection when more than one matches.
- Preview the exact entry, arguments, and working directory in CLI dry runs and the desktop launch dialog.
- Separate executable version evidence from source metadata and report unknown update status honestly.

## [1.0.0] - 2026-12-19

### Added
- Catalog of 30 tools with repo, category, and description.
- Folder scan with local version detection.
- Update check against latest GitHub releases, with cache.
- Launch from CLI and desktop UI.
- Desktop UI with dark mode, nested categories, and progress bar.

### Changed
- None.

### Deprecated
- None.

### Removed
- None.

### Fixed
- None.

### Security
- Update check runs only on request. No background network use.
