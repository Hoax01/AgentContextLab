import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECK = Path(__file__).resolve().parent / "examples/harder_study/check.py"
FUNCTION = """def eager_attention_forward(module, query, key, value, attention_mask, scaling=None):
    if scaling is None:
        scaling = query.size(-1) ** -0.5
    weights = torch.matmul(query, key.transpose(2, 3)) * scaling
    if attention_mask is not None:
        if attention_mask.ndim == 2:
            attention_mask = attention_mask[:, None, None, :]
        weights = weights + attention_mask[:, :, :, :key.shape[-2]]
    weights = nn.functional.softmax(weights, dim=-1)
    weights = nn.functional.dropout(weights, p=0, training=module.training)
    return torch.matmul(weights, value).transpose(1, 2).contiguous(), weights
"""


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is required for attention checks")
class HarderStudyTests(unittest.TestCase):
    def test_attention_checks_and_copy_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = [Path(temp) / f"src/transformers/models/{m}/modeling_{m}.py" for m in ("bert", "bart", "mbart")]
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# Copied from transformers.models.bert.modeling_bert.eager_attention_forward\n"
                                + FUNCTION, encoding="utf-8")
            cmd = [sys.executable, "-B", str(CHECK), temp, "attention_copies", "grade"]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            paths[2].write_text(paths[2].read_text(encoding="utf-8").replace("p=0", "p=0.1"), encoding="utf-8")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
