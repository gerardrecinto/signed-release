import json
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).parent.parent / "scripts" / "gate.py"
# app needs the number lib offers to be at least what app asks for, on every card
CHECK = """import os, pathlib, sys
have = int(pathlib.Path("lib/version").read_text())
need = int(pathlib.Path("app/needs").read_text())
bad = pathlib.Path("lib/bad_target")
sys.exit(have < need or (bad.exists() and bad.read_text() == os.environ["TARGET"]))
"""


def git(repo, *args):
    who = ["-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", "-C", str(repo), *who, *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def commit(repo, branch, **files):
    git(repo, "checkout", "-q", "-B", branch, "main")
    for name, text in files.items():
        (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", branch)


def make(tmp_path, name, **files):
    repo = tmp_path / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    commit(repo, "main", **files)
    return repo


def test_each_change_is_tested_on_the_latest_golden(tmp_path):
    lib = make(tmp_path, "lib", version="1")
    app = make(tmp_path, "app", needs="1")
    golden = tmp_path / "golden.json"
    golden.write_text(json.dumps({r.name: {"path": r.name, "commit": git(r, "rev-parse", "main")}
                                  for r in (lib, app)}))
    (tmp_path / "check.py").write_text(CHECK)
    commit(app, "too-early", needs="2")      # needs a lib that is not golden yet
    commit(lib, "upgrade", version="2")
    commit(lib, "clash", version="3")        # edits the same line as upgrade
    commit(lib, "one-bad-card", bad_target="card1")
    commit(app, "uses-upgrade", needs="2")

    changes = ["app=too-early", "lib=upgrade", "lib=clash", "lib=one-bad-card", "app=uses-upgrade"]
    run = subprocess.run(
        [sys.executable, str(GATE), str(golden), *[a for c in changes for a in ("-c", c)],
         "-t", "card0", "-t", "card1", "-t", "card2", "--", sys.executable, str(tmp_path / "check.py")],
        capture_output=True, text=True)

    assert run.returncode == 1
    assert [line.split(":")[0] for line in run.stdout.splitlines()] == [
        "REJECT app=too-early", "PASS   lib=upgrade", "REJECT lib=clash",
        "REJECT lib=one-bad-card", "PASS   app=uses-upgrade"]
    assert "tests failed on card1" in run.stdout
    pinned = json.loads(golden.read_text())
    assert git(lib, "show", pinned["lib"]["commit"] + ":version") == "2"
    assert git(app, "show", pinned["app"]["commit"] + ":needs") == "2"
    assert len(git(lib, "worktree", "list").splitlines()) == 1
