"""Récupération : Recall@k et MRR. Génération (--generation) : fidélité jugée par un LLM."""
import json, sys, time
from pathlib import Path
from docassistant.retrieval import search
from docassistant.config import USE_DENSE

QS = [json.loads(l) for l in (Path(__file__).parent / "questions.jsonl").read_text(encoding="utf-8").splitlines()]

def retrieval(dense, cat, k=5):
    qs = [x for x in QS if x["cat"] == cat]
    hits, mrr = 0, 0.0
    for x in qs:
        mods = [p["module"] for p in search(x["q"], x["version"], k, dense)]
        if x["module"] in mods:
            hits += 1
            mrr += 1 / (mods.index(x["module"]) + 1)
    print(f'{"hybride" if dense else "BM25"} [{cat}] : Recall@{k}={hits/len(qs):.3f} MRR={mrr/len(qs):.3f} (n={len(qs)})')

def generation(n=10):
    from docassistant.models import llm
    from docassistant.agent import ask, context
    judge, scores = llm(), []
    for x in QS[:n]:
        r = ask(x["q"], x["version"])
        verdict = judge.invoke(f'Sources:\n{context(r["passages"])}\n\nAnswer:\n{r["answer"]}\n\n'
                               "Is every claim supported by the sources? Reply only YES or NO.")
        scores.append(str(verdict.content).strip().upper().startswith("YES"))
        print(x["q"], "->", verdict.content)
        time.sleep(60)  # limite de tokens par minute de l'offre gratuite
    print(f"Fidélité : {sum(scores)/len(scores):.2f} (n={len(scores)})")

if __name__ == "__main__":
    for cat in ("en", "fr", "depannage"):
        retrieval(False, cat)
        if USE_DENSE:
            retrieval(True, cat)
    if "--generation" in sys.argv:
        generation()
