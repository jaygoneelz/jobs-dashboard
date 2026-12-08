import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers'))
import fingerprints as FP


class FakeEmbedder:
    def __init__(self):
        self.seen = []

    def embed(self, texts):
        self.seen += texts
        out = np.array([[len(t), 1.0, -2.0] for t in texts], dtype=np.float32)
        return out / np.linalg.norm(out, axis=1, keepdims=True)


def test_writes_one_vector_per_role_in_order(tmp_path):
    FP.update(tmp_path, [('a', 'Data analyst'), ('b', 'Chef')], FakeEmbedder())
    meta = json.loads((tmp_path / 'vectors.json').read_text())
    raw = np.frombuffer((tmp_path / 'vectors.bin').read_bytes(), dtype=np.int8).reshape(-1, meta['dim'])
    assert meta['ids'] == ['a', 'b'] and raw.shape == (2, 3)
    assert np.abs(raw).max() == 127


def test_reuses_vectors_for_roles_it_has_seen(tmp_path):
    FP.update(tmp_path, [('a', 'Data analyst')], FakeEmbedder())
    e = FakeEmbedder()
    FP.update(tmp_path, [('b', 'Chef'), ('a', 'Data analyst')], e)
    assert e.seen == ['Chef']
    assert json.loads((tmp_path / 'vectors.json').read_text())['ids'] == ['b', 'a']


def test_int8_keeps_the_ranking():
    rng = np.random.default_rng(1)
    jobs = rng.normal(size=(200, 384)).astype(np.float32)
    jobs /= np.linalg.norm(jobs, axis=1, keepdims=True)
    q = jobs[0] + 0.5 * rng.normal(size=384)
    q /= np.linalg.norm(q)
    packed = FP.quantise(jobs).astype(np.float32)
    approx = packed @ q / np.linalg.norm(packed, axis=1)
    assert list(np.argsort(-approx)[:10]) == list(np.argsort(-(jobs @ q))[:10])


def test_job_text_leads_with_the_title():
    assert FP.job_text('Chef', 'hospitality', 'Busy kitchen').startswith('Chef. Chef. hospitality.')


def test_a_role_gets_the_same_vector_whatever_it_is_batched_with():
    import pytest
    pytest.importorskip('onnxruntime')
    e = FP.Embedder()
    alone = e.embed(['Chef de partie'])[0]
    mixed = e.embed(['Chef de partie', 'Senior data engineer with ten years of experience in streaming pipelines ' * 5])[0]
    assert float(alone @ mixed) > 0.99999
