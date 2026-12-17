# Architecture

```mermaid
flowchart LR
  D[Doc CPython 3.12 / 3.13] --> I[Ingestion par section] --> S[(chunks.jsonl + Chroma)]
  U[Streamlit] --> R[LangGraph : router] --> T[Client MCP] --> M[Serveur MCP : 3 outils] --> H[BM25 + embeddings, RRF] --> S
  T --> G[Génération avec citations] --> U
```

## Limites connues (pistes d'amélioration)
- Routage par mots-clés.
- Les directives RST (signatures, versionchanged) restent en texte brut.
- Les liens pointent vers la page, pas vers la section.
- Questions du benchmark en anglais, pertinence jugée au niveau du module.
- Un processus MCP est relancé à chaque question (lent).

## Plan du rapport
Problème, données, architecture, choix techniques, résultats du benchmark, erreurs analysées, limites.
