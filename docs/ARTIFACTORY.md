# Publishing to Artifactory

CI publishes to `conan_server` and `pypiserver` on the runner, so it needs no account.
The commands below are the Artifactory equivalents. They have not been run against an Artifactory instance from this repo.

| Repository | Type | Holds |
|---|---|---|
| `conan-local` | Conan, local | packages this team builds |
| `pypi-local` | PyPI, local | wheels this team builds |
| `pypi-remote` | PyPI, remote | cache of pypi.org |
| `pypi` | PyPI, virtual | `pypi-local` then `pypi-remote`: the one URL developers use |
| `generic-local` | Generic | signed binaries and `SHA256SUMS` |

```bash
# Conan
conan remote add art "$ART_URL/api/conan/conan-local"
conan remote login art "$ART_USER" -p "$ART_TOKEN"
conan upload "framecheck/$(cat VERSION)" -r art --confirm

# Python
twine upload --repository-url "$ART_URL/api/pypi/pypi-local" -u "$ART_USER" -p "$ART_TOKEN" dist/*.whl
pip install --index-url "$ART_URL/api/pypi/pypi/simple" framecheck

# Signed binaries
for f in out/*; do
  curl -fsS -H "Authorization: Bearer $ART_TOKEN" -T "$f" "$ART_URL/generic-local/framecheck/$(cat VERSION)/"
done
```

Use a token scoped to deploy on the local repositories only, stored as an environment secret.
Resolve through the virtual repository so a name that exists locally wins over the public one.
Also set exclude patterns on `pypi-remote` for your internal package names, which closes the dependency confusion path.
