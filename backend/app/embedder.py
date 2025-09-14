# app/retriever.py
from __future__ import annotations
from typing import List, Dict, Any
import numpy as np

from .embedder import embed_texts

def _cosine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    # expects L2-normalized rows
    return a @ b.T

def _topk_idx(scores: np.ndarray, k: int) -> List[int]:
    k = max(0, min(k, scores.shape[0]))
    if k == 0:
        return []
    # argpartition for speed
    idx = np.argpartition(-scores, k-1, axis=0)[:k].flatten()
    # sort those by score desc
    idx = idx[np.argsort(scores[idx])[::-1]]
    return idx.tolist()

def retrieve_by_section(jd: str,
                        chunks: List[Dict[str, Any]],
                        budgets: Dict[str, int]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Return dict: section -> list of selected chunks with scores.
    """
    if not jd or not chunks:
        return {sec: [] for sec in budgets.keys()}

    # group chunks by section
    by_sec: Dict[str, List[Dict[str, Any]]] = {}
    for c in chunks:
        by_sec.setdefault(c.get("section", "experience"), []).append(c)

    out: Dict[str, List[Dict[str, Any]]] = {}
    for sec, limit in budgets.items():
        candidates = by_sec.get(sec, [])
        if not candidates or limit <= 0:
            out[sec] = []
            continue

        texts = [c.get("text", "") for c in candidates]
        # embed JD once per section along with candidates
        embs = embed_texts([jd] + texts)  # [1 + n, dim]
        jd_vec = embs[0:1, :]
        doc_vecs = embs[1:, :]

        # cosine similarity
        sims = _cosine(doc_vecs, jd_vec).reshape(-1)
        # top-k selection
        idxs = _topk_idx(sims, k=limit)

        sel = []
        for i in idxs:
            c = candidates[i]
            sel.append({
                "id": c.get("id"),
                "section": sec,
                "text": c.get("text", ""),
                "skills": c.get("skills", []),
                "score": float(sims[i]),
            })
        out[sec] = sel

    return out
