#!/usr/bin/env bash
# The whole Linux/macOS pipeline on your machine: the same script CI runs.
set -euo pipefail
cd "$(dirname "$0")"
for tool in python3 cmake gpg curl c++; do
  command -v "$tool" >/dev/null || { echo "missing: $tool (or open the repo in its dev container)" >&2; exit 1; }
done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "need Python 3.10 or newer" >&2; exit 1; }

python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements-ci.txt
export CONAN_HOME="${CONAN_HOME:-$PWD/.conan2}"
conan profile detect >/dev/null 2>&1 || true

step() { printf '\n=== %s\n' "$*"; }
rm -rf build dist out

step "C++: build, unit test, package with Conan, consume the package"
conan create . --build=missing -s compiler.cppstd=17

step "frametool binary and simulation tests"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build build >/dev/null
FRAMETOOL="$PWD/build/frametool" pytest -q

step "Python wheel"
python -m build --wheel --outdir dist . >/dev/null
ls dist

step "sign and verify"
mkdir -p out
cp build/frametool dist/*.whl out/
scripts/sign.sh out
scripts/verify.sh out out/release-key.asc

step "tamper check: a changed file must fail"
cp -R out build/tampered
echo x >> build/tampered/frametool
if scripts/verify.sh build/tampered build/tampered/release-key.asc >/dev/null 2>&1; then
  echo "tampered artifact passed verification" >&2; exit 1
fi
echo "rejected, as it should be"
cp -R out build/extra
echo x > build/extra/unsigned.bin
if scripts/verify.sh build/extra build/extra/release-key.asc >/dev/null 2>&1; then
  echo "unsigned file passed verification" >&2; exit 1
fi
echo "unsigned extra file rejected too"

step "publish to local repositories and install from them"
python scripts/publish_test.py

step "all stages passed"
