"""Tests de unidad para tools/lab_down.py (AG1-T5).

Mockean subprocess para no requerir sudo/containerlab ni el lab desplegado.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent.parent


def load_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tools_lab_down", REPO / "tools" / "lab_down.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestLabDown(unittest.TestCase):
    @patch("tools.lab_down.REPO", new_callable=lambda: Path("/tmp/opencode/down-repo"))
    def test_down_calls_netlab_down_and_removes_lock(self, _):
        mod = load_module()
        repo = mod.REPO
        repo.mkdir(parents=True, exist_ok=True)
        (repo / ".venv" / "bin").mkdir(parents=True, exist_ok=True)
        (repo / ".venv" / "bin" / "netlab").write_text("#!/bin/sh\n")
        (repo / "netlab.lock").write_text("netlab lock file, do not remove")

        calls = []
        def fake_sh(cmd, check=False):
            calls.append(list(cmd))
            class R:
                returncode = 0
            return R()

        with patch.object(mod, "sh", side_effect=fake_sh):
            rc = mod.main()

        self.assertEqual(rc, 0)
        netlab_down = [c for c in calls if c[1:] == ["down"]]
        self.assertTrue(
            any("netlab" in " ".join(c) and c[-1] == "down" for c in calls),
            f"no se llamó a netlab down: {calls}"
        )
        self.assertTrue(
            any("rm" in " ".join(c) and "netlab.lock" in " ".join(c)
                for c in calls),
            f"no se llamó a rm sobre netlab.lock: {calls}"
        )

    @patch("tools.lab_down.REPO", new_callable=lambda: Path("/tmp/opencode/down-repo2"))
    def test_down_idempotent_without_lock(self, _):
        mod = load_module()
        repo = mod.REPO
        repo.mkdir(parents=True, exist_ok=True)
        (repo / ".venv" / "bin").mkdir(parents=True, exist_ok=True)
        (repo / ".venv" / "bin" / "netlab").write_text("#!/bin/sh\n")

        calls = []
        def fake_sh(cmd, check=False):
            calls.append(list(cmd))
            class R:
                returncode = 0
            return R()

        with patch.object(mod, "sh", side_effect=fake_sh):
            rc = mod.main()

        self.assertEqual(rc, 0)
        self.assertTrue(
            any("netlab" in " ".join(c) for c in calls),
            f"debería llamar a netlab aunque no haya lock: {calls}"
        )


if __name__ == "__main__":
    unittest.main()
