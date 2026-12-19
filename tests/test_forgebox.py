import json, os, shutil, subprocess, sys, zipfile
from unittest.mock import Mock

import pytest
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
    assert not fb.is_newer((2, 0, 0), None)

def test_scan_finds_tool(tmp_path):
    make_tool(tmp_path)
    found = fb.scan([tmp_path])
    assert len(found) == 1
    item = found[0]
    assert item["name"] == "PixBatch" and item["version"] is None
    assert item["source_version"] == "1.0.0"
    assert item["source_version_file"] == "CHANGELOG.md"
    assert item["entry"].endswith("pixbatch.py")

def test_scan_skips_unknown(tmp_path):
    (Path(tmp_path) / "RandomFolder").mkdir()
    assert fb.scan([tmp_path]) == []

def test_updates_with_fake_fetcher(tmp_path):
    make_tool(tmp_path, version="1.0.0")
    found = fb.scan([tmp_path])
    rows, cache = fb.check_updates(found, cache={}, fetcher=lambda repo: (1, 1, 0))
    assert not rows[0]["update"] and rows[0]["latest"] == "1.1.0"
    assert rows[0]["update_status"] == "installed version unknown"
    rows2, _ = fb.check_updates(found, cache=cache, fetcher=lambda repo: (9, 9, 9))
    assert rows2[0]["latest"] == "1.1.0"

def test_launch_dry_run(tmp_path):
    make_tool(tmp_path)
    item = fb.scan([tmp_path])[0]
    runner = Mock()
    plan = fb.launch(item, dry_run=True, runner=runner)
    assert plan["argv"] == [str(Path(sys.executable).absolute()), item["entry"]]
    assert plan["cwd"] == str((tmp_path / "PixBatch").resolve())
    runner.assert_not_called()
    assert fb.launch(item, runner=runner) == plan
    runner.assert_called_once_with(plan["argv"], cwd=plan["cwd"])

def test_cache_roundtrip(tmp_path):
    p = tmp_path / "latest.json"
    fb.save_cache({"PixBatch": "1.2.0"}, p)
    assert fb.load_cache(p) == {"PixBatch": "1.2.0"}


def test_catalog_no_generic_fallbacks():
    for tool in fb.load_catalog():
        assert not ({"main.py", "app.py", "index.html"} & set(tool["entry_names"]))


def test_no_undeclared_launch(tmp_path):
    folder = tmp_path / "PixBatch"
    folder.mkdir()
    for name in ("main.py", "app.py", "index.html", "a_unrelated.py"):
        (folder / name).write_text("raise RuntimeError('must not run')\n")
    item = fb.scan([tmp_path])[0]
    assert item["entry_candidates"] == []
    assert item["entry"] is None
    with pytest.raises(ValueError, match="No declared launch"):
        fb.launch(item, dry_run=True)
    with pytest.raises(ValueError, match="not an available declared"):
        fb.launch(item, dry_run=True, entry_name="main.py")


def test_explicit_name_disambiguates_same_folder(tmp_path):
    folder = make_tool(tmp_path)
    (folder / "PixBatch.exe").write_bytes(b"not an executable")
    item = fb.scan([tmp_path])[0]
    assert item["entry"] is None
    assert len(item["entry_candidates"]) == 2
    with pytest.raises(ValueError, match="Multiple launch entries"):
        fb.launch(item, dry_run=True)
    assert fb.launch(item, dry_run=True, entry_name="pixbatch.py")["entry"].endswith("pixbatch.py")
    with pytest.raises(ValueError, match="not an available declared"):
        fb.launch(item, dry_run=True, entry_name="../pixbatch.py")


def test_launcher_does_not_pick_first_root(tmp_path, capsys):
    first, second = (tmp_path / n for n in ("first", "second"))
    make_tool(first)
    make_tool(second)
    assert len(fb.scan([first, first])) == 1
    rc = fb.main(["launch", str(first), str(second), "PixBatch", "--dry-run"])
    assert rc == 2
    assert "Multiple copies" in capsys.readouterr().err


def test_stale_scan_fails_closed_when_entry_disappears(tmp_path):
    folder = make_tool(tmp_path)
    item = fb.scan([tmp_path])[0]
    (folder / "pixbatch.py").unlink()
    runner = Mock()
    with pytest.raises(ValueError, match="No declared launch"):
        fb.launch(item, runner=runner)
    runner.assert_not_called()


def test_binary_metadata_is_not_checkout_metadata(tmp_path, monkeypatch):
    folder = make_tool(tmp_path, version="9.9.9")
    (folder / "pixbatch.py").unlink()
    target = folder / "PixBatch.exe"
    target.write_bytes(b"not an executable")
    def inspect(entry):
        assert entry == target
        return "1.2.3.0"
    monkeypatch.setattr(fb, "read_binary_version", inspect)
    item = fb.scan([tmp_path])[0]
    assert item["version"] == "1.2.3.0"
    assert item["source_version"] == "9.9.9"
    rows, _ = fb.check_updates([item], cache={"PixBatch": "1.2.4"})
    assert rows[0]["update_status"] == "update available"
    rows, _ = fb.check_updates([item], cache={"PixBatch": None})
    assert rows[0]["update_status"] == "latest version unknown"


@pytest.mark.skipif(os.name != "nt", reason="Windows VERSIONINFO")
def test_native_windows_version_resource(tmp_path):
    folder = make_tool(tmp_path)
    (folder / "pixbatch.py").unlink()
    # Reuse the current interpreter's version resource without executing the copied binary.
    target = folder / "PixBatch.exe"
    shutil.copyfile(sys.executable, target)
    row = fb.scan([tmp_path])[0]
    assert row["version"].startswith(f"{sys.version_info.major}.{sys.version_info.minor}.")
    assert row["version_source"] == "Windows executable file version"
    target.write_bytes(b"not a PE file")
    assert fb.scan([tmp_path])[0]["version"] is None


def test_unpacked_cli_preflight_does_not_execute_synthetic_script(tmp_path):
    package = tmp_path / "candidate.zip"
    with zipfile.ZipFile(package, "w") as archive:
        for name in ("forgebox.py", "forgebox_gui.py", "catalog.json"):
            archive.write(fb.HERE / name, name)
    extracted = tmp_path / "Unpacked Candidate"
    with zipfile.ZipFile(package) as archive:
        archive.extractall(extracted)
    root = tmp_path / "Tools With Spaces"
    folder = make_tool(root)
    (folder / "pixbatch.py").write_text("from pathlib import Path\nPath('started').touch()\n")
    base = [sys.executable, str(extracted / "forgebox.py")]
    inventory = json.loads(subprocess.check_output(base + ["scan", str(root)], text=True))
    assert inventory[0]["source_version"] == "1.0.0" and inventory[0]["version"] is None
    plan = json.loads(subprocess.check_output(
        base + ["launch", str(root), "PixBatch", "--dry-run"], text=True))
    assert plan["started"] is False
    assert plan["argv"][-1] == str(folder / "pixbatch.py")
    assert plan["cwd"] == str(folder)
    assert not (folder / "started").exists()


def test_declared_entry_link_cannot_escape(tmp_path):
    folder = make_tool(tmp_path)
    entry = folder / "pixbatch.py"
    entry.unlink()
    outside = tmp_path / "outside.py"
    outside.write_text("raise RuntimeError('must not run')\n")
    try:
        entry.symlink_to(outside)
    except OSError:
        pytest.skip("Cannot create symbolic links on this account")
    assert fb.scan([tmp_path])[0]["entry_candidates"] == []


def test_launch_declared_module_and_forward_exact_args(tmp_path, capsys):
    folder = tmp_path / "Source With Spaces" / "PixBatch"
    package = folder / "pixbatch"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(
        "import json, sys\nfrom pathlib import Path\n"
        "Path('received.json').write_text(json.dumps(sys.argv[1:]))\n")
    item = fb.scan([folder.parent])[0]
    target = str(package / "__main__.py")
    assert item["entry"] == target
    expected = [str(Path(sys.executable).absolute()), "-E", "-s", "-m",
                "pixbatch", "--usage", "two words"]
    args = ["launch", str(folder.parent), "PixBatch", "--arg=--usage", "--arg", "two words"]
    assert fb.main(args + ["--dry-run"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["argv"] == expected
    assert not (folder / "received.json").exists()
    def wait_child(argv, cwd):
        subprocess.run(argv, cwd=cwd, timeout=10, check=True)
    fb.launch(item, runner=wait_child, arguments=["--usage", "two words"])
    assert json.loads((folder / "received.json").read_text()) == ["--usage", "two words"]


def test_module_requires_explicit_declaration_and_package_init(tmp_path):
    folder = tmp_path / "PixBatch"
    package = folder / "pixbatch"
    package.mkdir(parents=True)
    (package / "__main__.py").write_text("")
    assert fb.scan([tmp_path])[0]["entry"] is None
    (package / "__init__.py").write_text("")
    tool = next(t for t in fb.load_catalog() if t["name"] == "PixBatch")
    assert fb.scan([tmp_path], [{**tool, "entry_names": ["pixbatch.py"]}])[0]["entry"] is None
