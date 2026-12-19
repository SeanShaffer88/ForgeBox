#!/usr/bin/env python3
"""ForgeBox - one hub for Sean's tools.

Scans local folders, matches tools from catalog.json, reads each tool's
local version, compares it with the latest GitHub release (cached, and
only when you ask), and launches tools. Stdlib only.
"""
import argparse, json, re, subprocess, sys, urllib.request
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
    if latest is None: return False
    if local is None: return True
    return latest > local

def read_local_version(folder):
    folder = Path(folder)
    for name in VERSION_FILES:
        f = folder / name
        if f.is_file():
            v = parse_version(f.read_text(encoding="utf-8", errors="ignore")[:2000])
            if v: return v
    return None

def find_entry(folder, tool):
    folder = Path(folder)
    for name in tool["entry_names"]:
        if (folder / name).is_file():
            return folder / name
    pys = sorted(folder.glob("*.py"))
    return pys[0] if pys else None

def scan(roots, catalog=None):
    catalog = catalog if catalog is not None else load_catalog()
    by_lower = {t["name"].lower(): t for t in catalog}
    found = []
    for root in roots:
        root = Path(root)
        if not root.is_dir(): continue
        for child in sorted(root.iterdir()):
            if child.is_dir() and child.name.lower() in by_lower:
                tool = by_lower[child.name.lower()]
                found.append({"name": tool["name"], "category": tool["category"],
                              "description": tool["description"], "repo": tool["repo"],
                              "path": str(child), "version": version_str(read_local_version(child)),
                              "entry": str(find_entry(child, tool)) if find_entry(child, tool) else None})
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
        out.append({**item, "latest": cache[item["name"]],
                    "update": is_newer(latest, local)})
    return out, cache

def launch(item, dry_run=False, runner=None):
    entry = item.get("entry")
    if not entry: raise ValueError(f"no entry file found for {item['name']}")
    if entry.endswith(".py"): cmd = [sys.executable, entry]
    else: cmd = [entry]
    if dry_run: return cmd
    (runner or subprocess.Popen)(cmd, cwd=item["path"])
    return cmd

def main(argv=None):
    ap = argparse.ArgumentParser(prog="forgebox", description="One hub for Sean's tools.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list the catalog")
    for name in ("scan", "updates", "launch"):
        p = sub.add_parser(name)
        p.add_argument("roots", nargs="*", help="folders to scan")
        if name == "launch":
            p.add_argument("name"); p.add_argument("--dry-run", action="store_true")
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
            rows, _ = check_updates(found, cache=cache, fetcher=lambda repo: parse_version(cache.get("") or ""))
            rows = [{**r, "latest": cache.get(r["name"]), "update": is_newer(parse_version(cache.get(r["name"]) or ""), parse_version(r["version"] or ""))} for r in found]
        for r in rows:
            mark = "UPDATE" if r["update"] else "ok"
            print(f"{r['name']:16} local {r['version'] or '?':8} latest {r['latest'] or '?':8} {mark}")
        return 0
    if args.cmd == "launch":
        match = [f for f in found if f["name"].lower() == args.name.lower()]
        if not match:
            print(f"Tool not found in scan roots: {args.name}", file=sys.stderr); return 2
        cmd = launch(match[0], dry_run=args.dry_run)
        print(" ".join(cmd)); return 0
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
