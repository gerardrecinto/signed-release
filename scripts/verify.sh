#!/usr/bin/env bash
# Usage: scripts/verify.sh DIR PUBLIC_KEY [FINGERPRINT]
# Pass the fingerprint you got out of band. A key that ships next to the files proves nothing by itself.
set -euo pipefail
dir=${1:?usage: verify.sh DIR PUBLIC_KEY [FINGERPRINT]}
key=$(cd "$(dirname "${2:?public key}")" && pwd)/$(basename "$2")
home=$(mktemp -d)
trap 'gpgconf --homedir "$home" --kill all >/dev/null 2>&1 || true; rm -rf "$home"' EXIT
export GNUPGHOME=$home

gpg --batch --quiet --import "$key"
if [[ -n "${3:-}" ]]; then
  got=$(gpg --batch --with-colons --list-keys | awk -F: '/^fpr/{print $10; exit}')
  [[ "$got" == "$3" ]] || { echo "key fingerprint is $got, expected $3" >&2; exit 1; }
fi
cd "$dir"
gpg --batch --quiet --verify SHA256SUMS.asc SHA256SUMS 2>/dev/null || { echo "BAD SIGNATURE on SHA256SUMS" >&2; exit 1; }
sum=(sha256sum)
command -v sha256sum >/dev/null || sum=(shasum -a 256)
"${sum[@]}" -c SHA256SUMS
# A file nobody signed must not ride along with the signed ones.
while read -r f; do
  awk '{print $2}' SHA256SUMS | grep -qxF -- "$f" || { echo "not in SHA256SUMS: $f" >&2; exit 1; }
done < <(find . -type f ! -name SHA256SUMS ! -name SHA256SUMS.asc ! -name release-key.asc | sed 's|^\./||')
echo "verified"
