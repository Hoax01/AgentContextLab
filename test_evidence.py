import json
from pathlib import Path
import tempfile
import unittest

import export_evidence


class EvidenceTests(unittest.TestCase):
    def test_export_requires_complete_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = {"status": "complete", "rows": [], "config": {}, "instructions": {}}
            path = root / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "complete pair"):
                export_evidence.export(path, "missing", 0)

    def test_scrub_nested_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = export_evidence.scrub({"text": [str(root / "file")]}, root)
            self.assertEqual(result["text"], ["<run>" + str(Path("/file"))])


if __name__ == "__main__":
    unittest.main()
