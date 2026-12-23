# Signing keys

- `release.yml` signs inside the `release` environment. Put `SIGNING_GPG_KEY` there with required reviewers.
- With no key configured, everything is signed with a throwaway key and the release notes say TEST-SIGNED.
- Publish your key fingerprint somewhere other than the release, and pass it to `scripts/verify.sh`.
- Windows: `SIGNING_PFX_BASE64` and `SIGNING_PFX_PASSWORD`. Public certificates issued today keep the private key in an HSM or cloud signing service, so for those replace the `signtool /f` line with the provider's signing call.
- Fork pull requests get no secrets, so they can only test-sign.

Report a problem through a private security advisory on this repository.
