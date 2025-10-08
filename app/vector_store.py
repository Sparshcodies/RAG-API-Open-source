import os
import faiss
import json
import numpy as np
from typing import List, Dict, Any, Optional

class VectorStore:
    def __init__(self, persist_path: Optional[str] = "./vector_store"):
        self.persist_path = persist_path
        os.makedirs(self.persist_path, exist_ok=True)

        self.index_path = os.path.join(self.persist_path, "index.faiss")
        self.meta_path = os.path.join(self.persist_path, "metadata.json")

        self.index = None
        self.metadata = {}

        self.load()

    def _create_index(self, dim: int):
        # Use L2 index, normalized embeddings for cosine sim
        self.index = faiss.IndexFlatIP(dim)

    def _normalize(self, vecs: np.ndarray) -> np.ndarray:
        faiss.normalize_L2(vecs)
        return vecs

    def upsert(self, key: str, embedding: List[float], metadata: Dict[str, Any]):
        vec = np.array([embedding], dtype="float32")
        if self.index is None:
            self._create_index(vec.shape[1])

        self._normalize(vec)
        self.index.add(vec)
        idx = self.index.ntotal - 1
        self.metadata[str(idx)] = {"key": key, "metadata": metadata}
        self.persist()

    def upsert_many(self, items: List[Dict[str, Any]]):
        if not items:
            return

        first_vec = np.array(items[0]["embedding"], dtype="float32")
        dim = first_vec.shape[0]
        if self.index is None:
            self._create_index(dim)

        embeddings = [np.array(it["embedding"], dtype="float32") for it in items]
        matrix = np.stack(embeddings, axis=0)
        self._normalize(matrix)

        self.index.add(matrix)
        start_id = self.index.ntotal - len(items)
        for i, it in enumerate(items):
            idx = start_id + i
            self.metadata[str(idx)] = {"key": it["key"], "metadata": it.get("metadata", {})}

        self.persist()

    def query(self, query_embedding: List[float], top_k: int = 5) -> List[Dict[str, Any]]:
        if self.index is None or self.index.ntotal == 0:
            return []

        q = np.array([query_embedding], dtype="float32")
        self._normalize(q)
        D, I = self.index.search(q, top_k)

        results = []
        for dist, idx in zip(D[0], I[0]):
            if str(idx) in self.metadata:
                entry = self.metadata[str(idx)]
                results.append({
                    "key": entry["key"],
                    "score": float(dist),
                    "metadata": entry["metadata"]
                })
        results.sort(key=lambda x: x["score"], reverse=True)
        return results

    def persist(self):
        """Persist FAISS index and metadata to disk."""
        if self.index is not None:
            faiss.write_index(self.index, self.index_path)
        with open(self.meta_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)

    def load(self):
        """Load FAISS index and metadata if they exist."""
        try:
            if os.path.exists(self.index_path):
                self.index = faiss.read_index(self.index_path)
            if os.path.exists(self.meta_path):
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
        except Exception:
            self.index = None
            self.metadata = {}

vector_store = VectorStore(persist_path="./vector_store")