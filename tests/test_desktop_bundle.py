"""Inspect the actual build: no catalog or private answers belong in JS assets."""

import io
import re
from types import SimpleNamespace
import unittest

from same_firm.catalog import PAIRS, TUTORIAL, TUTORIAL_EXPLANATION
from same_firm.desktop import DesktopHandler, DIST


@unittest.skipUnless((DIST / "index.html").is_file(), "Build desktop/ before running bundle acceptance checks")
class DesktopBundleTest(unittest.TestCase):
    def test_built_assets_contain_no_catalog_or_private_truth(self):
        assets = list(DIST.rglob("*.js")) + list(DIST.rglob("*.css")) + [DIST / "index.html"]
        self.assertTrue(list(DIST.rglob("*.js")))
        self.assertFalse(list(DIST.rglob("*.map")))
        combined = "\n".join(path.read_text() for path in assets)
        for pair in [TUTORIAL, *PAIRS.values()]:
            if pair is not TUTORIAL:
                self.assertNotIn(pair.pair_id, combined)
            for record in (pair.left, pair.right):
                self.assertNotIn(record.name, combined)
            for clue in pair.clues:
                self.assertNotIn(clue, combined)
        for value in (TUTORIAL_EXPLANATION, "benchmark.json", "steward_queue", "credible_interval_95", "sensitivity", "specificity", "pair_id", "catalog_version", "load_benchmark"):
            self.assertNotIn(value, combined)

    def test_built_entry_and_referenced_assets_served_without_source_tree(self):
        def get(path):
            raw = f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8799\r\n\r\n".encode()
            class Connection:
                output = b""
                def makefile(self, *args):
                    return io.BytesIO(raw)
                def sendall(self, data):
                    self.output += data
            connection = Connection()
            DesktopHandler(connection, ("127.0.0.1", 1234), SimpleNamespace(server_port=8799), service=None, dist=DIST)
            head, body = connection.output.split(b"\r\n\r\n", 1)
            return int(head.split()[1]), body, head
        status, body, head = get("/")
        self.assertEqual(status, 200)
        self.assertEqual(body, (DIST / "index.html").read_bytes())
        self.assertIn(b"frame-ancestors 'none'", head)
        paths = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', body.decode())
        self.assertGreaterEqual(len(paths), 2)
        for path in paths:
            status, body, head = get(path)
            self.assertEqual(status, 200)
            self.assertEqual(body, (DIST / path.lstrip("/")).read_bytes())
        for path in ("/src/main.tsx", "/../internal/benchmark.json", "/desktop/src/main.tsx", "/package.json", "/docs/RESEARCH-LANDSCAPE.md"):
            self.assertEqual(get(path)[0], 404)


if __name__ == "__main__":
    unittest.main()
