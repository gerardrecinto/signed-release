#!/usr/bin/env bash
# Publish the Conan package and the wheel to two local repositories, then install
# both into clean environments. Point the same commands at Artifactory in production.
# Needs: conan create already run, a wheel in dist/, requirements-ci.txt installed.
set -euo pipefail
version=$(cat VERSION)
work=$(mktemp -d)
pids=()
trap 'kill "${pids[@]}" 2>/dev/null || true; rm -rf "$work"' EXIT

mkdir -p "$work/conan_server" "$work/pypi"
cat > "$work/conan_server/server.conf" <<CONF
[server]
jwt_secret: local-test-only
jwt_expire_minutes: 10
ssl_enabled: False
port: 9300
public_port:
host_name: localhost
disk_storage_path: ./data
disk_authorize_timeout: 1800
updown_secret: local-test-only
[write_permissions]
*/*@*/*: ci
[read_permissions]
*/*@*/*: *
[users]
ci: local-test-only
CONF
conan_server --server_dir "$work/conan_server" >"$work/conan.log" 2>&1 & pids+=($!)
pypi-server run -p 9301 -i 127.0.0.1 -P . -a . "$work/pypi" >"$work/pypi.log" 2>&1 & pids+=($!)
for url in http://localhost:9300/v1/ping http://127.0.0.1:9301/simple/; do
  curl -fs --retry 30 --retry-delay 1 --retry-all-errors -o /dev/null "$url"
done

conan remote add local-test http://localhost:9300 --force
conan remote login local-test ci -p local-test-only
conan upload "framecheck/$version" -r local-test --confirm
twine upload --non-interactive --repository-url http://127.0.0.1:9301 -u ci -p local-test-only dist/*.whl

echo "--- consume from a clean cache"
(
  export CONAN_HOME="$work/clean-conan"
  conan profile detect >/dev/null 2>&1
  conan remote disable conancenter >/dev/null
  conan remote add local-test http://localhost:9300
  conan install --requires="framecheck/$version" -r local-test --build=never -s compiler.cppstd=17 --output-folder="$work/consume"
)
python3 -m venv "$work/venv"
"$work/venv/bin/pip" install -q --index-url http://127.0.0.1:9301/simple/ "framecheck==$version"
"$work/venv/bin/python" -c 'import framecheck; assert framecheck.decode(framecheck.encode(1, 2))[1] == 2'
conan remote remove local-test
echo "published and consumed framecheck $version"
