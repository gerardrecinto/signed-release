"""Publish the Conan package and the wheel to two local repositories, then use both
the way a stranger would: empty Conan cache, blank venv, a working directory outside
the checkout. The downloaded library has to compile, link and run.

Runs on Linux, macOS and Windows. Needs: `conan create` already run, a wheel in dist/,
requirements-ci.txt installed, CMake and a C++17 compiler. Ports 9300 and 9301 free.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CONAN_URL = "http://localhost:9300"
PYPI_URL = "http://127.0.0.1:9301/"
PASSWORD = "local-test-only"  # throwaway, both servers live for one run
NON_INTERACTIVE = ["-cc", "core:non_interactive=True"]

SERVER_CONF = f"""[server]
jwt_secret: {PASSWORD}
jwt_expire_minutes: 10
ssl_enabled: False
port: 9300
public_port:
host_name: localhost
disk_storage_path: ./data
disk_authorize_timeout: 1800
updown_secret: {PASSWORD}
[write_permissions]
*/*@*/*: ci
[read_permissions]
*/*@*/*: *
[users]
ci: {PASSWORD}
reader: {PASSWORD}
"""


def revisions(listing: dict, ref: str) -> set[tuple[str, str, str]]:
    """(recipe revision, package id, package revision) from `conan list --format=json`."""
    found = set()
    for cache in listing.values():
        for rrev, recipe in cache.get(ref, {}).get("revisions", {}).items():
            for package_id, package in recipe.get("packages", {}).items():
                found.update((rrev, package_id, prev) for prev in package.get("revisions", {}))
    return found


def same_binary(built: set, consumed: set) -> None:
    if not consumed or not consumed <= built:
        sys.exit(f"consumed {sorted(consumed)} is not what was built {sorted(built)}")


def run(*args, env=None, cwd=ROOT, capture=False) -> str:
    exe = shutil.which(str(args[0])) or str(args[0])
    result = subprocess.run([exe, *map(str, args[1:])], cwd=cwd, env=env, check=True,
                            text=True, stdout=subprocess.PIPE if capture else None)
    return result.stdout or ""


def must_fail(what: str, expected: str, *args, env=None, cwd=ROOT) -> None:
    exe = shutil.which(str(args[0])) or str(args[0])
    result = subprocess.run([exe, *map(str, args[1:])], cwd=cwd, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode == 0:
        sys.exit(f"{what}: succeeded, and it must not")
    if expected.lower() not in result.stdout.lower():
        sys.exit(f"{what}: failed for another reason:\n{result.stdout}")
    print(f"{what}: rejected, as it should be")


def serve(args: list, log: Path, url: str) -> subprocess.Popen:
    address = urlsplit(url)
    with socket.socket() as probe:
        if probe.connect_ex((address.hostname, address.port)) == 0:
            sys.exit(f"port {address.port} is already in use: stop what holds it")
    server = subprocess.Popen([shutil.which(args[0]) or args[0], *args[1:]],
                              stdout=log.open("w"), stderr=subprocess.STDOUT)
    for _ in range(30):
        if server.poll() is not None:
            break
        try:
            urllib.request.urlopen(url, timeout=2).close()
            return server
        except OSError:
            time.sleep(1)
    server.kill()
    sys.exit(f"{args[0]} did not start:\n{log.read_text()}")


def listing(ref: str, env=None) -> set:
    out = run("conan", "list", f"{ref}#*:*#*", "--format=json", env=env, capture=True)
    return revisions(json.loads(out), ref)


def fetch(ref: str, src: Path, build: Path, env: dict) -> list:
    """Download from the repository. Returns the CMake configure command."""
    run("conan", "install", f"--requires={ref}", "-r", "local-test", "--build=never",
        "-s", "compiler.cppstd=17", "-g", "CMakeDeps", "-g", "CMakeToolchain",
        f"--output-folder={build}", env=env, cwd=src)
    return ["cmake", "-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
            f"-DCMAKE_TOOLCHAIN_FILE={build / 'conan_toolchain.cmake'}"]


def build_consumer(ref: str, src: Path, build: Path, env: dict) -> Path:
    """An ordinary CMake project outside the checkout, fed only by the repository."""
    run(*fetch(ref, src, build, env), env=env, cwd=src)
    run("cmake", "--build", build, "--config", "Release", env=env, cwd=src)
    windows = os.name == "nt"
    return build / "Release" / "consumer.exe" if windows else build / "consumer"


def check_conan(ref: str, work: Path) -> None:
    built = listing(ref)
    run("conan", "remote", "add", "local-test", CONAN_URL, "--force")
    run("conan", "remote", "login", "local-test", "reader", "-p", PASSWORD)
    must_fail("upload by a read-only account", "permission",
              "conan", "upload", ref, "-r", "local-test", "--confirm", *NON_INTERACTIVE)
    run("conan", "remote", "login", "local-test", "ci", "-p", PASSWORD)
    run("conan", "upload", ref, "-r", "local-test", "--confirm")

    print("--- consume from an empty Conan cache")
    env = {**os.environ, "CONAN_HOME": str(work / "clean-conan")}
    run("conan", "profile", "detect", env=env, capture=True)
    run("conan", "remote", "disable", "conancenter", env=env)
    run("conan", "remote", "add", "local-test", CONAN_URL, env=env)
    src = work / "consumer"
    src.mkdir()
    for name in ("CMakeLists.txt", "consumer.cpp"):
        shutil.copy(ROOT / "test_package" / name, src)
    run(build_consumer(ref, src, work / "build", env), env=env, cwd=src)
    consumed = listing(ref, env)
    same_binary(built, consumed)
    for rrev, package_id, prev in sorted(consumed):
        print(f"linked and ran {ref}#{rrev}:{package_id}#{prev}")

    # Prove the check can fail: same metadata, library file gone.
    libs = [p for name in ("libframecheck.a", "framecheck.lib")
            for p in (work / "clean-conan").rglob(name)]
    if not libs:
        sys.exit("no downloaded library found to remove")
    for lib in libs:
        lib.unlink()
    must_fail("package with a missing library", "Library 'framecheck' not found",
              *fetch(ref, src, work / "build-broken", env), env=env, cwd=src)


def check_wheel(version: str, work: Path) -> None:
    wheels = [str(p) for p in (ROOT / "dist").glob(f"framecheck-{version}-*.whl")]
    if not wheels:
        sys.exit(f"no framecheck {version} wheel in dist/")
    upload = ["twine", "upload", "--non-interactive", "--repository-url", PYPI_URL, "-u", "ci"]
    must_fail("upload with a wrong password", "403", *upload, "-p", "wrong", *wheels)
    run(*upload, "-p", PASSWORD, *wheels)

    run(sys.executable, "-m", "venv", work / "venv")
    python = work / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(python, "-m", "pip", "install", "-q", "--no-cache-dir",
        "--index-url", f"{PYPI_URL}simple/", f"framecheck=={version}", cwd=work)
    run(python, "-I", "-c",
        "import os, sys, framecheck\n"
        "assert os.path.realpath(framecheck.__file__).startswith(os.path.realpath(sys.prefix))\n"
        "assert framecheck.decode(framecheck.encode(1, 2))[1] == 2\n"
        "print('imported from', framecheck.__file__)", cwd=work)


def main() -> None:
    from passlib.apache import HtpasswdFile

    version = (ROOT / "VERSION").read_text().strip()
    servers = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve()
        (work / "conan_server").mkdir()
        (work / "conan_server" / "server.conf").write_text(SERVER_CONF)
        (work / "pypi").mkdir()
        users = HtpasswdFile(str(work / "htpasswd"), new=True)
        users.set_password("ci", PASSWORD)
        users.save()
        try:
            servers.append(serve(["conan_server", "--server_dir", str(work / "conan_server")],
                                 work / "conan.log", f"{CONAN_URL}/v1/ping"))
            servers.append(serve(["pypi-server", "run", "-p", "9301", "-i", "127.0.0.1",
                                  "-a", "update", "-P", str(work / "htpasswd"), str(work / "pypi")],
                                 work / "pypi.log", f"{PYPI_URL}simple/"))
            check_conan(f"framecheck/{version}", work)
            check_wheel(version, work)
        finally:
            subprocess.run([shutil.which("conan") or "conan", "remote", "remove", "local-test"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for server in servers:
                server.terminate()
                server.wait(timeout=10)
    print(f"published and consumed framecheck {version}")


if __name__ == "__main__":
    main()
