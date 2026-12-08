"""Sentence embeddings with the same ONNX model files the browser uses, so CV and job vectors are comparable."""
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


class Embedder:
    def __init__(self, model_dir, pooling='mean', max_len=256, query_prefix=''):
        d = Path(model_dir)
        self.tok = Tokenizer.from_file(str(d / 'tokenizer.json'))
        self.tok.enable_truncation(max_len)
        self.tok.enable_padding(pad_id=0, pad_token='[PAD]')
        self.sess = ort.InferenceSession(str(d / 'onnx' / 'model_quantized.onnx'), providers=['CPUExecutionProvider'])
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.pooling, self.query_prefix = pooling, query_prefix

    def embed(self, texts, batch=32, query=False):
        out = []
        for i in range(0, len(texts), batch):
            chunk = [(self.query_prefix + t) if query else t for t in texts[i:i + batch]]
            enc = self.tok.encode_batch(chunk)
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {'input_ids': ids, 'attention_mask': mask}
            if 'token_type_ids' in self.inputs:
                feed['token_type_ids'] = np.zeros_like(ids)
            h = self.sess.run(None, feed)[0]
            if self.pooling == 'cls':
                v = h[:, 0]
            else:
                m = mask[..., None].astype(np.float32)
                v = (h * m).sum(1) / np.maximum(m.sum(1), 1e-9)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.vstack(out) if out else np.zeros((0, 384), dtype=np.float32)


MODELS = {
    'minilm': dict(model_dir='/tmp/models/all-MiniLM-L6-v2', pooling='mean'),
    'bge': dict(model_dir='/tmp/models/bge-small-en-v1.5', pooling='cls', query_prefix='Represent this sentence for searching relevant passages: '),
}


def cv_chunks(text, words=160, step=100):
    w = text.split()
    if len(w) <= words:
        return [' '.join(w)]
    return [' '.join(w[i:i + words]) for i in range(0, max(1, len(w) - words + step), step)]


def job_text(j):
    return f"{j['title']}. {j['title']}. {j.get('family', '')}. {j.get('text', '')}"
