# ForgeBox

One hub for Sean's tools. Local first. Stdlib only.

ForgeBox scans your folders, finds your tools, shows each version, checks GitHub for new releases, and launches tools from one place.

## Features
- Catalog of 30 tools in `catalog.json`: name, repo, category, and a short line for each tool.
- Scan any folder set. ForgeBox matches folder names to the catalog.
- Local version read from VERSION, pyproject.toml, CHANGELOG.md, or package.json.
- Update check against the latest GitHub release, with a local cache. It runs only when you ask.
- Launch a tool from the CLI or the desktop UI.
- Desktop UI: dark mode, nested categories, progress bar.

## Install
1. Get Python 3.10 or newer.
2. Download the release zip and unzip it.
3. Open a terminal in the folder.
4. Run `python forgebox.py list`.

## Commands
```
python forgebox.py list
python forgebox.py scan C:\Tools E:\Repo
python forgebox.py updates C:\Tools
python forgebox.py updates C:\Tools --online
python forgebox.py launch C:\Tools PixBatch --dry-run
python forgebox.py launch C:\Tools PixBatch
python forgebox_gui.py
```

## Good to know
- Scan and list work fully offline.
- Update check needs the net. It caches results in `~/.forgebox/latest.json`.
- Launch runs the first known entry file in the tool folder.

## License
MIT
