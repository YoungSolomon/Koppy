# app/skills_normalizer.py
from __future__ import annotations
from typing import Dict, List, Set

ALIASES: Dict[str, Set[str]] = {
    "python": {"python", "py"},
    "java": {"java"},
    "c++": {"c++", "cpp"},
    "c": {"c"},
    "sql": {"sql", "postgres", "postgresql", "mysql", "sqlite"},
    "javascript": {"javascript", "js"},
    "typescript": {"typescript", "ts"},
    "react": {"react"},
    "node.js": {"node", "nodejs", "node.js"},
    "flask": {"flask"},
    "fastapi": {"fastapi"},
    "django": {"django"},
    "aws": {"aws", "amazon web services"},
    "gcp": {"gcp", "google cloud"},
    "azure": {"azure"},
    "docker": {"docker"},
    "kubernetes": {"k8s", "kubernetes"},
    "linux": {"linux", "unix"},
    "git": {"git", "github", "gitlab"},
    "pytorch": {"pytorch", "torch"},
    "tensorflow": {"tensorflow", "tf"},
}

BUCKETS: Dict[str, Set[str]] = {
    "Languages": {"python", "java", "c++", "c", "javascript", "typescript", "sql"},
    "Frameworks": {"react", "node.js", "flask", "fastapi", "django"},
    "Cloud": {"aws", "gcp", "azure"},
    "Tools": {"docker", "kubernetes", "linux", "git"},
    "ML": {"pytorch", "tensorflow"},
}

def normalize(tokens: List[str]) -> Dict[str, List[str]]:
    lower = {t.lower() for t in tokens}
    canon: Set[str] = set()
    for name, syns in ALIASES.items():
        if lower & syns:
            canon.add(name)
    out: Dict[str, List[str]] = {k: [] for k in BUCKETS}
    for s in sorted(canon):
        for bucket, vocab in BUCKETS.items():
            if s in vocab:
                out[bucket].append(s)
    # prune empty
    return {k: v for k, v in out.items() if v}
