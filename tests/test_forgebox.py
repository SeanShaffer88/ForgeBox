import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import forgebox as fb

def make_tool(root, name="PixBatch", version="1.0.0"):
    d = Path(root) / name; d.mkdir(parents=True)
    (d / "CHANGELOG.md").write_text(f"# Changelog\n\n## [{version}] - 2026-01-01\n")
    (d / (name.lower() + ".py")).write_text("print('hi')\n")
    return d

def test_catalog_unique():
    cat = fb.load_catalog()
    assert len(cat) >= 25
    for t in cat:
        assert t["repo"].startswith("SeanShaffer88/")

def test_version_parse_and_compare():
    assert fb.parse_version("v1.2.3") == (1, 2, 3)
    assert fb.parse_version("no version") is None
    assert fb.is_newer((1, 2, 0), (1, 1, 9))
    assert not fb.is_newer((1, 0, 0), (1, 0, 0))
    assert fb.is_newer((2, 0, 0), None)

def test_scan_finds_tool(tmp_path):
    make_tool(tmp_path)
    found = fb.scan([tmp_path])
    assert len(found) == 1
    item = found[0]
    assert item["name"] == "PixBatch" and item["version"] == "1.0.0"
    assert item["entry"].endswith("pixbatch.py")

def test_scan_skips_unknown(tmp_path):
    (Path(tmp_path) / "RandomFolder").mkdir()
    assert fb.scan([tmp_path]) == []

def test_updates_with_fake_fetcher(tmp_path):
    make_tool(tmp_path, version="1.0.0")
    found = fb.scan([tmp_path])
    rows, cache = fb.check_updates(found, cache={}, fetcher=lambda repo: (1, 1, 0))
    assert rows[0]["update"] and rows[0]["latest"] == "1.1.0"
    rows2, _ = fb.check_updates(found, cache=cache, fetcher=lambda repo: (9, 9, 9))
    assert rows2[0]["latest"] == "1.1.0"

def test_launch_dry_run(tmp_path):
    make_tool(tmp_path)
    item = fb.scan([tmp_path])[0]
    cmd = fb.launch(item, dry_run=True)
    assert cmd[1].endswith("pixbatch.py")

def test_cache_roundtrip(tmp_path):
    p = tmp_path / "latest.json"
    fb.save_cache({"PixBatch": "1.2.0"}, p)
    assert fb.load_cache(p) == {"PixBatch": "1.2.0"}
