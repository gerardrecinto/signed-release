# signed-release

**[Try it in your browser](https://gerardrecinto.github.io/signed-release/)**: flip one bit in a motor command and watch the controller refuse it.

A C++ and Python project whose pipeline builds on Linux and Windows, tests against a simulated motor controller, packages with Conan, signs the output, and proves a tampered copy is rejected.

[![ci](https://github.com/gerardrecinto/signed-release/actions/workflows/ci.yml/badge.svg)](https://github.com/gerardrecinto/signed-release/actions/workflows/ci.yml)

## Run it

Linux or macOS, with Python 3.10+, CMake 3.20+, a C++17 compiler, GnuPG and curl:

```bash
git clone https://github.com/gerardrecinto/signed-release && cd signed-release
./ci.sh
```

It ends with `=== all stages passed`. Ports 9300 and 9301 must be free.
No toolchain installed? Open the folder in the dev container (`.devcontainer/`) and run the same command.

## What runs

| Stage | What it proves | Where |
|---|---|---|
| `conan create` | the library builds, passes its tests, and another project can consume the package | [`conanfile.py`](conanfile.py), [`test_package/`](test_package) |
| simulation tests | the compiled C++ tool drives a simulated controller: limits, corruption, retransmits | [`tests/test_sim.py`](tests/test_sim.py) |
| wheel | the Python codec matches the C++ one on shared vectors | [`tests/vectors.txt`](tests/vectors.txt) |
| GPG manifest | a changed file fails verification | [`scripts/sign.sh`](scripts/sign.sh), [`scripts/verify.sh`](scripts/verify.sh) |
| Authenticode (Windows CI) | the `.exe` verifies, and a copy with one byte flipped does not | [`scripts/sign-windows.ps1`](scripts/sign-windows.ps1) |
| publish and consume | Conan package and wheel install from repositories into a clean cache | [`scripts/publish-test.sh`](scripts/publish-test.sh) |
| release | tag matches `VERSION`, build provenance attested | [`release.yml`](.github/workflows/release.yml) |

Reuse the build from another repository:

```yaml
jobs:
  build:
    uses: gerardrecinto/signed-release/.github/workflows/build.yml@v0.1.0
```

The called workflow runs `./ci.sh` and `scripts/sign-windows.ps1` from your repository, so copy those first (or start from this repo as a template).

## Golden base gate

For releases built from several repositories. [`scripts/gate.py`](scripts/gate.py) pins one known-good commit per repo, merges a change onto it, and tests it next to the others on every target. A pass moves the pin forward. A failure leaves it where it was, so the next change still starts from a good base.

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/pytest tests/test_gate.py -v
```

The test queues five changes across two repos: one that arrives before its dependency, one with a merge conflict, one that fails on a single card, and two good ones. Targets are names passed to your test command. No hardware is in the loop.

## Limits

- Signatures use throwaway keys unless you supply real ones. See [SECURITY.md](SECURITY.md).
- CI publishes to `conan_server` and `pypiserver`, not Artifactory. Commands for Artifactory are in [docs/ARTIFACTORY.md](docs/ARTIFACTORY.md) and are untested here.
- The controller is simulated. No hardware is in the loop.
- Runs on GitHub-hosted runners. No self-hosted runner fleet is set up.

## If it fails

| You see | Do this |
|---|---|
| `missing: cmake` (or another tool) | install it, or use the dev container |
| `Address already in use` | free ports 9300 and 9301 |
| `ERROR: Invalid setting` from Conan | delete `.conan2/` and run again |
| `tapi error: malformed file` on macOS | the Command Line Tools SDK is newer than the compiler: `export SDKROOT=$(DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcrun --sdk macosx --show-sdk-path)` |
| `Wrong user or password` in the publish step | another Conan server already holds port 9300 |
