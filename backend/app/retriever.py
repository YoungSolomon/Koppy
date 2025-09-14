# app/retriever.py
from __future__ import annotations
from typing import List, Dict, Any, Tuple
import numpy as np
import faiss

from .embedder import embed_texts

# Optional cross-encoder (safe to disable if model download is an issue)
_USE_XENCODER = True
try:
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    _X_TOK = AutoTokenizer.from_pretrained("cross-encoder/ms-marco-MiniLM-L-6-v2")
    _X_MOD = AutoModelForSequenceClassification.from_pretrained(
        "cross-encoder/ms-marco-MiniLM-L-6-v2"
    )
except Exception:
    _USE_XENCODER = False
    _X_TOK = None  # type: ignore
    _X_MOD = None  # type: ignore

def _faiss_topk(q: np.ndarray, D: np.ndarray, ids: List[str], k: int) -> List[Tuple[str, float]]:
    index = faiss.IndexFlatIP(D.shape[1])
    index.add(D)
    sims, I = index.search(q.reshape(1, -1), k)
    out: List[Tuple[str, float]] = []
    for j, s in zip(I[0], sims[0]):
        if j == -1:
            continue
        out.append((ids[j], float(s)))
    return out

def _xscore(query: str, passage: str) -> float:
    assert _X_TOK is not None and _X_MOD is not None
    import torch
    with torch.no_grad():
        toks = _X_TOK(query, passage, truncation=True, max_length=512, return_tensors="pt")
        score = _X_MOD(**toks).logits.squeeze().item()
    return float(score)

def _jd_bullets(jd: str) -> List[str]:
    parts = [p.strip(" -•\n\r\t") for p in jd.split("\n") if p.strip()]
    # Deduplicate small items
    seen = set(); out=[]
    for p in parts:
        k = p.lower()
        if k not in seen:
            out.append(p)
            seen.add(k)
    return out

def retrieve_by_section(jd: str, chunks: List[Dict[str, Any]], budgets: Dict[str, int]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Returns {section: [ {id, text, score, skills} ... ]} with per-section budgets.
    """
    if not chunks:
        return {k: [] for k in budgets}

    ids = [c["id"] for c in chunks]
    texts = [c["text"] for c in chunks]
    secs = [c["section"] for c in chunks]
    X = embed_texts(texts)  # (N, dim)

    # Build a simple section->indices map
    idx_by_sec: Dict[str, List[int]] = {}
    for i, s in enumerate(secs):
        idx_by_sec.setdefault(s, []).append(i)

    bullets = _jd_bullets(jd)
    if not bullets:
        bullets = [jd]

    out: Dict[str, List[Dict[str, Any]]] = {k: [] for k in budgets}

    for sec, budget in budgets.items():
        # Query vector is the mean of JD bullet embeddings (or just JD)
        qv = embed_texts(bullets).mean(axis=0)
        # Restrict to that section (if we saw such chunks); else all chunks
        cand_idx = idx_by_sec.get(sec, list(range(len(chunks))))
        if not cand_idx:
            continue
        D = X[cand_idx]
        id_slice = [ids[i] for i in cand_idx]
        # ANN top 50
        k = min(50, len(cand_idx))
        ann = _faiss_topk(qv, D, id_slice, k)
        # Re-rank by cross-encoder if enabled
        if _USE_XENCODER:
            scored = []
            for cid, _sim in ann:
                i = ids.index(cid)
                passage = texts[i]
                try:
                    s2 = _xscore(jd, passage)
                except Exception:
                    s2 = _sim
                scored.append((cid, s2))
            scored.sort(key=lambda x: x[1], reverse=True)
        else:
            scored = ann
        # Select top budget
        keep = scored[:budget]
        for cid, score in keep:
            i = ids.index(cid)
            out[sec].append({
                "id": cid,
                "text": texts[i],
                "score": float(score),
                "skills": chunks[i].get("skills", []),
            })

    return out
