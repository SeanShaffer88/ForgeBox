#!/usr/bin/env python3
"""ForgeBox - one hub for Sean's tools.

Scans local folders, matches tools from catalog.json, reads each tool's
binary and source versions separately, compares known binary versions with
the latest GitHub release (cached, and only when you ask), and plans or
launches declared entries. Stdlib only.
"""
import argparse, json, os, re, subprocess, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG_PATH = HERE / "catalog.json"
CACHE_PATH = Path.home() / ".forgebox" / "latest.json"
VERSION_FILES = ("VERSION", "version.txt", "pyproject.toml", "CHANGELOG.md", "package.json")

def load_catalog(path=CATALOG_PATH):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    names = [t["name"] for t in data["tools"]]
    if len(names) != len(set(names)):
        raise ValueError("duplicate tool name in catalog")
    return data["tools"]

def parse_version(text):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None

def version_str(v):
    return ".".join(str(x) for x in v) if v else None

def is_newer(latest, local):
    return latest is not None and local is not None and latest > local


def read_source_version(folder):
    for name in VERSION_FILES:
        try:
            source = folder / name
            if source.is_symlink() or source.resolve().parent != folder:
                continue
            with source.open(encoding="utf-8-sig", errors="replace") as stream:
                data = stream.read(8192)
            if name == "package.json":
                data = json.loads(data).get("version", "")
            elif name == "pyproject.toml":
                project = re.search(r"(?ms)^\[project]\s*\n(.*?)(?=^\[|\Z)", data)
                data = next(iter(re.findall(r'(?m)^version\s*=\s*["\']([^"\']+)', project[1] if project else "")), "")
            elif name == "CHANGELOG.md":
                data = next(iter(re.findall(r"(?m)^#{2,}\s+\[?v?(\d+\.\d+\.\d+)", data)), "")
            v = parse_version(data)
            if v:
                return version_str(v), name
        except (OSError, RuntimeError, ValueError, AttributeError, TypeError):
            continue
    return None, None


def read_binary_version(entry):
    """Read the selected Windows executable's fixed VERSIONINFO without running it."""
    if os.name != "nt" or entry.suffix.lower() != ".exe":
        return None
    import ctypes
    from ctypes import wintypes
    version = ctypes.WinDLL("version", use_last_error=True)
    size_fn = version.GetFileVersionInfoSizeW
    size_fn.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    size_fn.restype = wintypes.DWORD
    size = size_fn(str(entry), None)
    if not size or size > 1024 * 1024:
        return None
    data = ctypes.create_string_buffer(size)
    read = version.GetFileVersionInfoW
    read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    read.restype = wintypes.BOOL
    if not read(str(entry), 0, size, data):
        return None
    query = version.VerQueryValueW
    query.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR,
                      ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.UINT)]
    query.restype = wintypes.BOOL
    value = ctypes.c_void_p()
    length = wintypes.UINT()
    if not query(data, "\\", ctypes.byref(value), ctypes.byref(length)) or length.value < 52:
        return None
    start = ctypes.addressof(data)
    if value.value is None or not start <= value.value <= start + size - 52:
        return None
    signature, _, major_minor, patch_build = (wintypes.DWORD * 4).from_address(value.value)
    if signature != 0xFEEF04BD or not (major_minor or patch_build):
        return None
    return ".".join(map(str, (major_minor >> 16, major_minor & 65535,
                              patch_build >> 16, patch_build & 65535)))


def entry_token(entry, folder):
    return entry.relative_to(folder).as_posix()


def declared_entries(folder, tool):
    folder = Path(folder).resolve()
    entries = []
    for name in tool["entry_names"]:
        if not isinstance(name, str):
            continue
        entry = folder / name
        is_module = re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*/__main__\.py", name)
        is_file = (entry.name == name and entry.parent == folder
                   and entry.suffix.lower() in {".exe", ".py"} and ":" not in name)
        if not (is_file or is_module):
            continue
        try:
            if entry.is_symlink() or entry.resolve() != entry or not entry.is_file():
                continue
            if is_module:
                init = entry.parent / "__init__.py"
                if init.is_symlink() or init.resolve() != init or not init.is_file():
                    continue
        except (OSError, RuntimeError):
            continue
        if entry not in entries:
            entries.append(entry)
    return entries


def scan(roots, catalog=None):
    catalog = catalog if catalog is not None else load_catalog()
    by_lower = {t["name"].lower(): t for t in catalog}
    found = []
    seen = set()
    for root in roots:
        root = Path(root).resolve()
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name.lower() not in by_lower:
                continue
            tool = by_lower[child.name.lower()]
            try:
                resolved = child.resolve()
            except (OSError, RuntimeError):
                continue
            if resolved != child or (resolved, tool["name"]) in seen:
                continue
            child = resolved
            seen.add((child, tool["name"]))
            entries = declared_entries(child, tool)
            entry = entries[0] if len(entries) == 1 else None
            source_version, source_file = read_source_version(child)
            version = read_binary_version(entry) if entry else None
            found.append({"name": tool["name"], "category": tool["category"],
                          "description": tool["description"], "repo": tool["repo"],
                          "path": str(child), "version": version,
                          "version_source": "Windows executable file version" if version else None,
                          "source_version": source_version, "source_version_file": source_file,
                          "entry": str(entry) if entry else None,
                          "declared_entries": list(tool["entry_names"]),
                          "entry_candidates": [str(p) for p in entries]})
    return found

def fetch_latest(repo, opener=None):
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers={"User-Agent": "ForgeBox", "Accept": "application/vnd.github+json"})
    open_fn = opener or urllib.request.urlopen
    with open_fn(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return parse_version(data.get("tag_name", ""))

def load_cache(path=CACHE_PATH):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception: return {}

def save_cache(cache, path=CACHE_PATH):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

def check_updates(found, cache=None, fetcher=fetch_latest):
    cache = dict(cache if cache is not None else load_cache())
    out = []
    for item in found:
        if item["name"] not in cache:
            try: cache[item["name"]] = version_str(fetcher(item["repo"]))
            except Exception: cache[item["name"]] = None
        latest = parse_version(cache[item["name"]] or "")
        local = parse_version(item["version"] or "")
        if latest is None:
            status = "latest version unknown"
        elif local is None:
            status = "installed version unknown"
        elif is_newer(latest, local):
            status = "update available"
        else:
            status = "no newer release"
        out.append({**item, "latest": cache[item["name"]], "update": status == "update available",
                    "update_status": status})
    return out, cache


def launch_plan(item, entry_name=None, arguments=()):
    folder = Path(item["path"])
    if folder.resolve() != folder or not folder.is_dir():
        raise ValueError(f"Tool folder changed after scanning: {folder}. Rescan before launching.")
    entries = declared_entries(folder, {"entry_names": item["declared_entries"]})
    if entry_name is not None:
        entries = [p for p in entries if entry_token(p, folder) == entry_name]
        if not entries:
            raise ValueError(f"{entry_name!r} is not an available declared entry for {item['name']}.")
    if not entries:
        raise ValueError(f"No declared launch entry found for {item['name']} in {folder}.")
    if len(entries) > 1:
        choices = ", ".join(entry_token(p, folder) for p in entries)
        raise ValueError(f"Multiple launch entries for {item['name']}: {choices}. Select an exact entry.")
    entry = entries[0]
    if entry.suffix.lower() == ".py":
        interpreter = Path(sys.executable)
        if not sys.executable or not interpreter.is_file():
            raise ValueError("Python interpreter unavailable.")
        if entry.parent != folder:
            cmd = [str(interpreter.absolute()), "-E", "-s", "-m", entry.parent.name]
        else:
            cmd = [str(interpreter.absolute()), str(entry)]
    else:
        if os.name != "nt":
            raise ValueError("Windows executables require Windows.")
        cmd = [str(entry)]
    return {"name": item["name"], "entry": str(entry), "entry_name": entry_token(entry, folder),
            "argv": cmd + list(arguments), "cwd": str(folder)}


def launch(item, dry_run=False, runner=None, entry_name=None, arguments=()):
    plan = launch_plan(item, entry_name=entry_name, arguments=arguments)
    if not dry_run:
        (runner or subprocess.Popen)(plan["argv"], cwd=plan["cwd"])
    return plan

def main(argv=None):
    ap = argparse.ArgumentParser(prog="forgebox", description="One hub for Sean's tools.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list the catalog")
    for name in ("scan", "updates", "launch"):
        p = sub.add_parser(name)
        p.add_argument("roots", nargs="*", help="folders to scan")
        if name == "launch":
            p.add_argument("name")
            p.add_argument("--entry", help="exact catalog-declared entry")
            p.add_argument("--arg", action="append", default=[], metavar="VALUE",
                           help="append one tool argument; for flags use --arg=--flag")
            p.add_argument("--dry-run", action="store_true", help="print the launch plan without starting a process")
        if name == "updates":
            p.add_argument("--online", action="store_true", help="fetch latest releases, then cache them")
    args = ap.parse_args(argv)
    if args.cmd == "list":
        for t in load_catalog():
            print(f"{t['name']:16} {t['category']:10} {t['description']}")
        return 0
    roots = args.roots or [str(Path.home())]
    found = scan(roots)
    if args.cmd == "scan":
        print(json.dumps(found, indent=2)); return 0
    if args.cmd == "updates":
        cache = load_cache()
        if args.online:
            rows, cache = check_updates(found, cache={})
            save_cache(cache)
        else:
            rows, _ = check_updates(found, cache=cache, fetcher=lambda _: None)
        for r in rows:
            source = f" (source {r['source_version']}, {r['source_version_file']})" if r["source_version"] else ""
            print(f"{r['name']:16} installed {r['version'] or '?'}{source}; "
                  f"latest {r['latest'] or '?'}: {r['update_status']}")
        return 0
    if args.cmd == "launch":
        match = [f for f in found if f["name"].lower() == args.name.lower()]
        try:
            if not match:
                raise ValueError(f"Tool not found in scan roots: {args.name}")
            if len(match) > 1:
                locations = ", ".join(f["path"] for f in match)
                raise ValueError(f"Multiple copies found for {args.name}: {locations}. Specify one scan root.")
            plan = launch(match[0], dry_run=args.dry_run, entry_name=args.entry, arguments=args.arg)
        except (ValueError, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps({**plan, "started": not args.dry_run}, indent=2))
        return 0
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
