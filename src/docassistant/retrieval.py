"""Recherche hybride BM25 + embeddings, fusion RRF, filtre par version."""
import json, re
from functools import lru_cache
from rank_bm25 import BM25Okapi
from .config import DATA, USE_DENSE, COLLECTION
from .models import embed

STOPWORDS = set("a an the of to from in on with and or is are be how do i it its for by as at this that when".split())

def tokenize(s):
    return [w for w in re.findall(r"[a-z0-9_]+", s.lower()) if w not in STOPWORDS]

@lru_cache
def corpus(version):
    path = DATA / "chunks.jsonl"
    with path.open(encoding="utf-8") as f:
        docs = [c for c in map(json.loads, f) if c["version"] == version]
    if not docs:
        raise ValueError(f"Version inconnue : {version}")
    bm25 = BM25Okapi([tokenize(f'{c["module"]} {c["module"]} {c["title"]} {c["text"]}') for c in docs])
    return docs, bm25, {c["id"]: c for c in docs}

def rrf(rankings, k=60, bm25_weight=1.0):
    scores = {}
    for source, ranking in enumerate(rankings):
        weight = bm25_weight if source == 0 else 1.0
        for rank, key in enumerate(ranking):
            scores[key] = scores.get(key, 0) + weight / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)

def search(query, version, k=5, dense=USE_DENSE, bm25_weight=1.0):
    docs, bm25, by_id = corpus(version)
    s = bm25.get_scores(tokenize(query))
    rankings = [[docs[i]["id"] for i in sorted(range(len(docs)), key=lambda i: -s[i])[:30] if s[i] > 0]]
    if dense:
        import chromadb
        col = chromadb.PersistentClient(str(DATA / "chroma")).get_collection(COLLECTION, embedding_function=None)
        rankings.append(col.query(query_embeddings=embed([query]), n_results=30, where={"version": version})["ids"][0])
    return [by_id[i] for i in rrf(rankings, bm25_weight=bm25_weight)[:k] if i in by_id]
