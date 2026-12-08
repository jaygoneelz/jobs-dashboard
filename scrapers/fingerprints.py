"""Meaning fingerprints for job adverts. Uses the same model files the browser loads for the CV, so the
vectors are comparable. Each view gets vectors.bin (int8, one row per role) and vectors.json (ids, dim)."""
import json
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent.parent / 'docs' / 'models' / 'minilm'


class Embedder:
    def __init__(self, model_dir=MODEL, max_len=256):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        d = Path(model_dir)
        self.tok = Tokenizer.from_file(str(d / 'tokenizer.json'))
        self.tok.enable_truncation(max_len)
        self.tok.no_padding()
        self.sess = ort.InferenceSession(str(d / 'onnx' / 'model_quantized.onnx'), providers=['CPUExecutionProvider'])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def embed(self, texts):
        """One text per run: the quantised model scales over the whole batch, so batching would make a role's
        vector depend on its neighbours and drift from what the browser computes for a CV."""
        out = []
        for t in texts:
            ids = np.array([self.tok.encode(t).ids], dtype=np.int64)
            feed = {'input_ids': ids, 'attention_mask': np.ones_like(ids)}
            if 'token_type_ids' in self.inputs:
                feed['token_type_ids'] = np.zeros_like(ids)
            v = self.sess.run(None, feed)[0][0].mean(0)
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32).reshape(-1, 384)


def job_text(title, family, text):
    return f'{title}. {title}. {family}. {text}'


def quantise(v):
    """Scale each row so its largest value is 127. Cosine ignores per-row scale, so ranking survives."""
    peak = np.maximum(np.abs(v).max(axis=1, keepdims=True), 1e-9)
    return np.round(v / peak * 127).astype(np.int8)


def _load(data_dir):
    try:
        meta = json.loads((data_dir / 'vectors.json').read_text())
        raw = np.frombuffer((data_dir / 'vectors.bin').read_bytes(), dtype=np.int8).reshape(-1, meta['dim'])
        return dict(zip(meta['ids'], raw))
    except (OSError, ValueError, KeyError):
        return {}


def update(data_dir, items, embedder=None):
    """items: [(id, text)] in the order the view publishes them. Roles already fingerprinted keep their vector."""
    data_dir = Path(data_dir)
    old = _load(data_dir)
    new = [(i, t) for i, t in items if i not in old]
    if new:
        vecs = quantise((embedder or Embedder()).embed([t for _, t in new]))
        old.update(zip([i for i, _ in new], vecs))
    rows = [old[i] for i, _ in items]
    dim = len(rows[0]) if rows else 384
    (data_dir / 'vectors.bin').write_bytes(np.array(rows, dtype=np.int8).reshape(-1, dim).tobytes())
    (data_dir / 'vectors.json').write_text(json.dumps({'model': 'all-MiniLM-L6-v2', 'dim': dim, 'ids': [i for i, _ in items]}, separators=(',', ':')))
    return len(new)
