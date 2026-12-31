"""The publish check must accept only the exact binary that was built."""

import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from publish_test import revisions, same_binary, serve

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


class Ok(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()


def test_a_server_already_on_the_port_is_not_taken_for_ours(tmp_path):
    other = HTTPServer(("127.0.0.1", 0), Ok)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    ours = [sys.executable, "-c", "import time; time.sleep(30)"]
    try:
        with pytest.raises(SystemExit, match="already in use"):
            serve(ours, tmp_path / "log", f"http://127.0.0.1:{other.server_port}/")
    finally:
        other.shutdown()
