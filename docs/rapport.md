# Rapport technique (brouillon) : assistant de documentation versionnée

## 1. Problème
Un développeur doit trouver l'instruction valable pour sa version de Python (3.12 ou 3.13).

## 2. Données
Sources RST de CPython (dossiers library, tutorial, howto, whatsnew), branches 3.12 et 3.13 :
12 183 passages. Métadonnées : version, module, titre, url, changements balisés.
Les branches évoluent : noter la date d'ingestion.

## 3. Architecture
Voir `architecture.md`. LangGraph : router, appel d'un outil MCP, génération avec citations.

## 4. Choix techniques
- Découpage par section, 2500 caractères au maximum.
- BM25 et embeddings fusionnés par RRF, qui évite de comparer des scores d'échelles différentes.
- Filtre de version appliqué dans la recherche elle-même.
- Outils MCP : search_documentation, compare_versions, find_troubleshooting_steps.

## 5. Évaluation
Pertinence : le module attendu figure parmi les 5 premiers passages.

| BM25 seul | n | Recall@5 | MRR |
|---|---|---|---|
| Anglais | 52 | 0,865 | 0,681 |
| Dépannage | 8 | 0,875 | 0,750 |
| Français | 8 | 0,375 | 0,292 |

Hybride : À MESURER. Fidélité de la génération : À MESURER.

## 6. Analyse
Ablation BM25 (Recall@5 / MRR) :

| Variante | Anglais | Dépannage | Français |
|---|---|---|---|
| Sans filtrage | 0,865 / 0,681 | 0,875 / 0,750 | 0,375 / 0,292 |
| Mots vides retirés (retenue) | 0,904 / 0,693 | 0,875 / 0,812 | 0,375 / 0,292 |
| Mots vides et pluriels | 0,904 / 0,686 | 0,875 / 0,812 | 0,375 / 0,229 |

Attention : la variante est choisie sur le benchmark lui-même. Il faut la confirmer sur de nouvelles questions.
Le tableau de la section 5 correspond à la version sans filtrage.

L'échec en français s'explique probablement par la différence de langue avec le corpus.
À COMPLÉTER : exemples de questions ratées et correction testée.

## 7. Limites
Routage par mots-clés, pertinence au niveau du module, petits groupes de questions,
juge LLM du même modèle que le générateur.

## 8. Conclusion
À COMPLÉTER après les mesures.
