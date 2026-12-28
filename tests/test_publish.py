"""The publish check must accept only the exact binary that was built."""

import pytest

from publish_test import revisions, same_binary

BUILT = {("rrev1", "pkg1", "prev1")}


def test_reads_revisions_from_conan_list():
    listing = {"Local Cache": {"framecheck/0.1.0": {"revisions": {"rrev1": {"packages": {
        "pkg1": {"revisions": {"prev1": {}}}}}}}}}
    assert revisions(listing, "framecheck/0.1.0") == BUILT


def test_same_binary_passes():
    same_binary(BUILT, BUILT)


@pytest.mark.parametrize("consumed", [
    set(),
    {("rrev2", "pkg1", "prev1")},
    {("rrev1", "pkg1", "prev2")},
])
def test_missing_or_different_revision_fails(consumed):
    with pytest.raises(SystemExit):
        same_binary(BUILT, consumed)
