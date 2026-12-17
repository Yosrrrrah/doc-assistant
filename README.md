# Assistant de documentation technique versionnée (Python 3.12 / 3.13)

## Installation
    python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
    pip install -r requirements.txt && pip install -e .
    cp .env.example .env

Mettez votre clé dans `.env` (`GROQ_API_KEY=...`), jamais dans le code ni sur GitHub.
Sans clé, l'application affiche le meilleur passage.

## Utilisation
    python -m docassistant.ingest        # indexation (les embeddings prennent du temps)
    streamlit run app/streamlit_app.py
    python benchmark/evaluate.py         # ajouter --generation avec une clé API
    pytest
`USE_DENSE=0` désactive les embeddings (BM25 seul, plus rapide).
