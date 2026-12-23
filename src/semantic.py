"""Cosine search over local Nomic embeddings with a content-keyed cache."""

import hashlib
import json
from urllib.request import Request, urlopen

import numpy as np

from .dataset_loader import DEFAULT_DATA_DIR

MODEL = "nomic-embed-text:latest"


def embed(texts, prefix):
    vectors = []
    for i in range(0, len(texts), 32):
        payload = json.dumps(
            dict(model=MODEL, input=[prefix + t for t in texts[i : i + 32]])
        ).encode()
        request = Request(
            "http://127.0.0.1:11434/api/embed", payload, {"Content-Type": "application/json"}
        )
        with urlopen(request, timeout=90) as response:
            vectors.extend(json.load(response)["embeddings"])
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.ndim != 2 or len(matrix) != len(texts) or not np.isfinite(matrix).all():
        raise ValueError("Invalid embeddings")
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9)


class Index:
    def __init__(self, rows, source):
        self.rows = rows
        self.source = source
        texts = [r[source] for r in rows]
        folder = DEFAULT_DATA_DIR / "vectors"
        folder.mkdir(exist_ok=True)
        key = hashlib.sha256(json.dumps([MODEL, source, texts]).encode()).hexdigest()
        path = folder / (key + ".npy")
        if not path.exists():
            from tempfile import NamedTemporaryFile

            vectors = embed(texts, "search_document: ")
            with NamedTemporaryFile(dir=folder, delete=False) as temp:
                np.save(temp, vectors)
            from pathlib import Path

            Path(temp.name).replace(path)
        self.matrix = np.load(path, allow_pickle=False)

    def search(self, text, limit=5):
        query = embed([text], "search_query: ")[0]
        scores = self.matrix @ query
        return [
            dict(self.rows[i], similarity=round(float(scores[i]), 4))
            for i in np.argsort(-scores)[:limit]
            if scores[i] >= 0.45
        ]


if __name__ == "__main__":
    from .corpus import candidates

    for language in ("english", "galo"):
        index = Index(candidates(), language)
        print(
            language, len(index.rows), index.matrix.shape, index.search(index.rows[1][language], 1)
        )
