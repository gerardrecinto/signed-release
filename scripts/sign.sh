#!/usr/bin/env bash
# Usage: scripts/sign.sh DIR
# Writes DIR/SHA256SUMS, DIR/SHA256SUMS.asc and DIR/release-key.asc.
# Set SIGNING_GPG_KEY (armored private key, no passphrase) for a real release.
# Without it a throwaway TEST key is generated, which proves the steps and nothing about who built it.
set -euo pipefail
dir=${1:?usage: sign.sh DIR}
home=$(mktemp -d)
trap 'gpgconf --homedir "$home" --kill all >/dev/null 2>&1 || true; rm -rf "$home"' EXIT
export GNUPGHOME=$home

if [[ -n "${SIGNING_GPG_KEY:-}" ]]; then
  gpg --batch --quiet --import <<<"$SIGNING_GPG_KEY"
else
  echo "SIGNING_GPG_KEY not set: signing with a throwaway TEST key" >&2
  gpg --batch --quiet --passphrase '' --quick-generate-key 'TEST KEY do not trust <test@example.invalid>' ed25519 sign 1d
fi

cd "$dir"
rm -f SHA256SUMS SHA256SUMS.asc release-key.asc
sum=(sha256sum)
command -v sha256sum >/dev/null || sum=(shasum -a 256)
find . -type f ! -name SHA256SUMS | LC_ALL=C sort | sed 's|^\./||' | while read -r f; do "${sum[@]}" "$f"; done > SHA256SUMS
gpg --batch --quiet --armor --detach-sign --output SHA256SUMS.asc SHA256SUMS
gpg --batch --armor --export > release-key.asc
echo "signed $(wc -l < SHA256SUMS | tr -d ' ') files, key $(gpg --batch --with-colons --list-keys | awk -F: '/^fpr/{print $10; exit}')"
