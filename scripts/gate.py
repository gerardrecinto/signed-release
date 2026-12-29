#!/usr/bin/env python3
"""Golden base gate for changes that span several repositories.

The golden file pins one known-good commit per repository. Each queued change is
merged onto its golden commit, next to the golden commits of every other repo,
and tested on every target. If all pass, the merge becomes the new golden commit
(G + 1) and the next change is tested on top of it. If not, golden stays as it is.

    gate.py golden.json -c app=feature/x -c lib=fix-y -t card0 -t card1 -- python3 test.py

golden.json: {"lib": {"path": "../lib", "commit": "<sha>"}, ...}
The test command runs in a folder with one checkout per repo, with TARGET set.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

WHO = ["-c", "user.name=gate", "-c", "user.email=gate@localhost", "-c", "commit.gpgsign=false"]


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *WHO, *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def try_change(golden, repos, name, ref, targets, command):
    """Return (merged commit, None) if the change passes, else (None, reason)."""
    with tempfile.TemporaryDirectory() as work:
        added = []
        try:
            for repo, pin in golden.items():
                tree = Path(work, repo)
                git(repos[repo], "worktree", "add", "--quiet", "--detach", str(tree), pin["commit"])
                added.append((repos[repo], tree))
            tree = Path(work, name)
            try:
                commit = git(repos[name], "rev-parse", "--verify", ref + "^{commit}")
                git(tree, "merge", "--no-ff", "--quiet", "-m", f"gate: {ref}", commit)
            except subprocess.CalledProcessError:
                return None, "does not merge onto golden"
            # Run every target, so one bad card is not hidden by the next good one.
            failed = [t for t in targets
                      if subprocess.run(command, cwd=work, env={**os.environ, "TARGET": t}).returncode]
            if failed:
                return None, "tests failed on " + ", ".join(failed)
            merged = git(tree, "rev-parse", "HEAD")
            # keeps the new golden commit from being garbage collected
            git(repos[name], "update-ref", "refs/gate/golden", merged)
            return merged, None
        finally:
            for repo, tree in added:
                git(repo, "worktree", "remove", "--force", str(tree))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        sys.exit("gate.py: put the test command after --")
    split = argv.index("--")
    command = argv[split + 1:]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("golden", type=Path)
    parser.add_argument("-c", "--change", action="append", required=True, metavar="REPO=REF")
    parser.add_argument("-t", "--target", action="append", metavar="NAME")
    args = parser.parse_args(argv[:split])
    golden = json.loads(args.golden.read_text())
    # repo paths are relative to the golden file, not to where this runs
    repos = {name: args.golden.parent / pin["path"] for name, pin in golden.items()}
    rejected = 0
    for change in args.change:
        name, _, ref = change.partition("=")
        if name not in golden or not ref:
            sys.exit(f"gate.py: {change}: use REPO=REF with a repo from {args.golden}")
        try:
            merged, reason = try_change(golden, repos, name, ref, args.target or ["default"], command)
        except FileNotFoundError as err:
            sys.exit(f"gate.py: cannot run the test command: {err}")
        if reason:
            rejected += 1
            print(f"REJECT {change}: {reason}", flush=True)
        else:
            golden[name]["commit"] = merged
            args.golden.write_text(json.dumps(golden, indent=2) + "\n")
            print(f"PASS   {change}: golden {name} is now {merged[:8]}", flush=True)
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main())
