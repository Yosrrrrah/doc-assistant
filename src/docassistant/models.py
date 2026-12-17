"""Modèle d'embeddings multilingue (local) et LLM Groq."""
from functools import lru_cache
from .config import EMBED_MODEL, LLM_MODEL, DATA

@lru_cache
def embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(EMBED_MODEL, cache_dir=str(DATA / "models"))

def embed(texts):
    return [v.tolist() for v in embedder().embed(texts, batch_size=32)]

def llm():
    from langchain_groq import ChatGroq
    return ChatGroq(model=LLM_MODEL, temperature=0, max_tokens=1500, max_retries=6)
