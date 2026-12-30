"""Multi-file checks using isolated script execution and a NumPy attention adapter."""
import ast
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

workspace, task, mode = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
root = Path(__file__).parent

if task == "sdk_utf8":
    for subtask in ("readme_utf8", "schema_utf8"):
        subprocess.run([sys.executable, "-B", str(root / "history_check.py"), str(workspace), subtask, mode],
                       check=True, encoding="utf-8")
elif task == "attention_copies":
    paths = [workspace / f"src/transformers/models/{m}/modeling_{m}.py" for m in ("bert", "bart", "mbart")]
    functions = []
    for path in paths:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "eager_attention_forward")
        functions.append(fn)
    if mode == "public":
        sys.exit(0)
    assert len({ast.dump(fn, include_attributes=False) for fn in functions}) == 1, "Copied functions differ"
    for path in paths[1:]:
        assert "# Copied from transformers.models.bert.modeling_bert.eager_attention_forward" in path.read_text(encoding="utf-8")

    import numpy as np

    class Tensor(np.ndarray):
        def size(self, dim):
            return self.shape[dim]

        def dim(self):
            return self.ndim

        def transpose(self, dim0, dim1):
            return self.swapaxes(dim0, dim1)

        def contiguous(self):
            return self

        def unsqueeze(self, dim):
            return np.expand_dims(self, dim).view(Tensor)

    def softmax(x, dim):
        ex = np.exp(x - np.max(x, axis=dim, keepdims=True))
        return ex / np.sum(ex, axis=dim, keepdims=True)

    torch = SimpleNamespace(matmul=np.matmul)
    nn = SimpleNamespace(functional=SimpleNamespace(softmax=softmax, dropout=lambda x, **kwargs: x))
    q = np.arange(2 * 2 * 3 * 4, dtype=float).reshape(2, 2, 3, 4).view(Tensor) / 20
    k = (q * 0.7 + 0.1).view(Tensor)
    v = (q * 0.3 - 0.5).view(Tensor)
    padding = np.array([[0, 0, -10000, 0], [0, -10000, 0, 0]], dtype=float).view(Tensor)
    full = padding[:, None, None, :]
    future = ast.parse("from __future__ import annotations").body[0]
    for fn in functions:
        ns = {"torch": torch, "nn": nn}
        code = compile(ast.fix_missing_locations(ast.Module(body=[future, fn], type_ignores=[])), "<attention>", "exec")
        exec(code, ns)
        for mask, scaling in ((None, None), (padding, None), (full, 0.25)):
            output, weights = ns["eager_attention_forward"](SimpleNamespace(training=False), q, k, v, mask, scaling=scaling)
            scores = np.matmul(np.asarray(q), np.swapaxes(np.asarray(k), -1, -2))
            scores *= scaling if scaling is not None else q.shape[-1] ** -0.5
            if mask is not None:
                scores += np.asarray(full)[..., :k.shape[-2]]
            exp = np.exp(scores - scores.max(axis=-1, keepdims=True))
            expected = exp / exp.sum(axis=-1, keepdims=True)
            np.testing.assert_allclose(weights, expected, rtol=1e-7, atol=1e-7)
            np.testing.assert_allclose(output, np.matmul(expected, np.asarray(v)).swapaxes(1, 2), rtol=1e-7, atol=1e-7)
else:
    raise ValueError(task)
