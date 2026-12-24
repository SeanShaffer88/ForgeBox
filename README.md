<div align="center">

<h1>ForgeBox</h1>
<p><strong>Find, inspect and launch trusted local developer tools from a single catalog.</strong></p>
<p><a href="https://github.com/SeanShaffer88/ForgeBox/releases/download/v1.1.0/ForgeBox-v1.1.0.zip">Source ZIP</a> · <a href="https://github.com/SeanShaffer88/ForgeBox/releases/download/v1.1.0/SHA256SUMS">SHA-256</a> · <a href="https://github.com/SeanShaffer88/ForgeBox/releases/tag/v1.1.0">Release notes v1.1.0</a> · <a href="#install">Quick start</a> · <a href="CHANGELOG.md">Changelog</a></p>
<p><a href="https://github.com/SeanShaffer88/ForgeBox/releases/tag/v1.1.0"><img src="https://img.shields.io/github/v/release/SeanShaffer88/ForgeBox" alt="Latest release"></a>
<a href="#install"><img src="https://img.shields.io/badge/platform-Python%203.10%2B-555555" alt="Supported target"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/SeanShaffer88/ForgeBox" alt="MIT license"></a>
<a href="https://github.com/SeanShaffer88/ForgeBox/releases"><img src="https://img.shields.io/github/downloads/SeanShaffer88/ForgeBox/total?label=asset%20downloads" alt="Release asset downloads"></a>
<a href="https://github.com/SeanShaffer88/ForgeBox/actions/workflows/ci.yml"><img src="https://github.com/SeanShaffer88/ForgeBox/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI on main"></a></p>
<p>Quick guides: <a href="#install">English</a> · <a href="docs/i18n/README.es.md">Español</a> · <a href="docs/i18n/README.fr.md">Français</a> · <a href="docs/i18n/README.de.md">Deutsch</a> · <a href="docs/i18n/README.it.md">Italiano</a> · <a href="docs/i18n/README.pt-BR.md">Português (Brasil)</a> · <a href="docs/i18n/README.pl.md">Polski</a> · <a href="docs/i18n/README.ja.md">日本語</a> · <a href="docs/i18n/README.zh-Hans.md">简体中文</a></p>
<p><sub>Localized quick guides are machine-assisted and pending native-language review; they do not imply app-interface localization.</sub></p>
</div>

One hub for Sean's tools. Local first. Stdlib only.

ForgeBox scans your folders, finds your tools, shows each version, checks GitHub for new releases, and launches tools from one place.

## Features
- Catalog of 30 tools in `catalog.json`: name, repo, category, and a short line for each tool.
- Scan any folder set. ForgeBox matches folder names to the catalog.
- Scan reports the selected Windows executable's file version when available. It lists source versions from VERSION, version.txt, pyproject.toml, CHANGELOG.md, or package.json separately.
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

Pass one tool argument at a time with `--arg`. Example for a source checkout:
`python forgebox.py launch E:\Repo PixBatch --entry pixbatch/__main__.py --arg=--help --dry-run`.
ForgeBox does not install Python packages or dependencies.

## Good to know
- Scan and list work fully offline.
- Update check needs the net. It caches results in `~/.forgebox/latest.json`.
- Launch allows only `.py` and Windows `.exe` names explicitly declared for the tool in `catalog.json`. Declared Python packages can also use a relative `package/__main__.py` entry. No generic script or HTML fallback. A directory can appear in the inventory without any launchable file.
- `--dry-run` prints JSON with the absolute entry path, argument list, working directory, and `"started": false`. The desktop UI previews these details before starting a process. A plan does not run the file, verify its dependencies, or prove that it will start.
- If two scan roots contain the same tool, give one root. If that folder has multiple declared entries, use `--entry` with the exact entry, for example `python forgebox.py launch C:\Tools PixBatch --entry pixbatch.py --dry-run`.
- Version scans do not run tools. Source versions and missing executable version resources yield “installed version unknown,” not “update available.” Updates compare the first three numeric components of the executable file version and release tag. This is not a signature check or an authenticity guarantee. Only scan and launch from folders you trust.

## License
MIT

## Release verification
The tag workflow builds a ZIP and `SHA256SUMS` as a workflow artifact. It does
not publish or replace a public release. Verify the extracted package on
Windows before uploading it to a new release; keep prior release assets intact.
