"""Tests de unidad para tools/snapshot.py (AG0-T4).

No requieren el lab desplegado: mockean las lecturas de OPNsense y clab.
"""

import json
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent.parent


def load_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "tools_snapshot", REPO / "tools" / "snapshot.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestSnapshotSave(unittest.TestCase):
    @patch(
        "tools.snapshot.REPO", new_callable=lambda: Path("/tmp/opencode/snap-repo-save")
    )
    def test_save_creates_snapshot_dir_with_meta(self, _):
        mod = load_module()
        (mod.REPO / "opnsense").mkdir(parents=True, exist_ok=True)
        (mod.REPO / "opnsense" / "config-stock-current.xml").write_text(
            "<?xml version='1.0'?><opnsense/>"
        )
        (mod.REPO / "netlab.lock").write_text("netlab lock file, do not remove")

        with patch.object(
            mod, "read_opnsense_config", return_value="<?xml version='1.0'?><opnsense/>"
        ):
            with patch.object(mod, "read_clab_containers", return_value=[]):
                with patch.object(mod, "read_netlab_lock", return_value=True):
                    mod.save("snap-01", repo=mod.REPO)

        snap_dir = mod.REPO / ".snapshots" / "snap-01"
        self.assertTrue(snap_dir.is_dir())
        self.assertTrue((snap_dir / "config.xml").exists())
        self.assertTrue((snap_dir / "containers.json").exists())
        self.assertTrue((snap_dir / "meta.json").exists())
        meta = json.loads((snap_dir / "meta.json").read_text())
        self.assertIn("git_sha", meta)
        self.assertIn("ts_utc", meta)
        self.assertTrue(meta["netlab_lock"])
        shutil.rmtree(str(mod.REPO), ignore_errors=True)


class TestSnapshotRestore(unittest.TestCase):
    @patch(
        "tools.snapshot.REPO",
        new_callable=lambda: Path("/tmp/opencode/snap-repo-restore"),
    )
    def test_restore_reports_diff_when_config_changed(self, _):
        mod = load_module()
        snap_dir = mod.REPO / ".snapshots" / "snap-01"
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / "config.xml").write_text("VERSION_A")
        (snap_dir / "containers.json").write_text(json.dumps([]))
        (snap_dir / "meta.json").write_text(
            json.dumps({"git_sha": "abc", "netlab_lock": True})
        )

        (mod.REPO / "opnsense").mkdir(parents=True, exist_ok=True)
        with patch.object(mod, "read_opnsense_config", return_value="VERSION_B"):
            with patch.object(mod, "read_clab_containers", return_value=[]):
                diff = mod.restore("snap-01", repo=mod.REPO, apply=False)

        fields = [d["field"] for d in diff["differences"]]
        self.assertIn("config.xml", fields)
        shutil.rmtree(str(mod.REPO), ignore_errors=True)

    @patch(
        "tools.snapshot.REPO",
        new_callable=lambda: Path("/tmp/opencode/snap-repo-restore2"),
    )
    def test_restore_no_snapshot_raises(self, _):
        mod = load_module()
        with self.assertRaises(FileNotFoundError):
            mod.restore("no-existe", repo=mod.REPO)


if __name__ == "__main__":
    unittest.main()
