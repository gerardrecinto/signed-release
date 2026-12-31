"""The recipe revision must depend on the sources, not on what ran in the checkout."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("conan"), reason="conan is not installed")


def test_python_caches_do_not_change_the_recipe_revision(tmp_path):
    checkout = tmp_path / "checkout"
    for item in ("conanfile.py", "CMakeLists.txt", "VERSION", "include", "src", "tests"):
        source, target = ROOT / item, checkout / item
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target)
    env = {**os.environ, "CONAN_HOME": str(tmp_path / "conan-home")}

    def export() -> str:
        out = subprocess.run(["conan", "export", str(checkout), "--format=json"], env=env,
                             check=True, capture_output=True, text=True).stdout
        return json.loads(out)["reference"]

    before = export()
    (checkout / "tests" / "__pycache__").mkdir()
    (checkout / "tests" / "__pycache__" / "test_sim.cpython-312.pyc").write_bytes(b"\x00cache")
    assert export() == before


def test_checkout_line_endings_do_not_change_the_recipe_revision():
    """Git for Windows converts to CRLF by default, which changes the revision."""
    files = ["conanfile.py", "CMakeLists.txt", "VERSION", "include/framecheck/frame.hpp",
             "src/frame.cpp", "tests/vectors.txt"]
    out = subprocess.run(["git", "check-attr", "eol", "--", *files], cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout.splitlines()
    assert out == [f"{name}: eol: lf" for name in files]
