# Présentation (environ 10 minutes) et démonstration

## Diapositives
1. Problème : une réponse juste pour une version peut être fausse pour une autre.
2. Données : doc Python 3.12 et 3.13, découpage par section, métadonnées.
3. Architecture : reprendre le schéma de `architecture.md`.
4. Recherche : BM25, embeddings, fusion RRF, filtre de version.
5. Agent LangGraph et les 3 outils MCP.
6. Résultats : tableaux du rapport (ne montrer que ce qui a été mesuré).
7. Limites et suite : français, routage par mots-clés, reranker.

## Démonstration (à répéter avant le jour J)
1. `How to read a TOML file?` : montrer les citations et ouvrir un lien.
2. Même question avec 3.12 sélectionné : montrer le filtre de version.
3. `What changed in pathlib glob between 3.12 and 3.13?` : outil compare_versions.
4. `JSONDecodeError when parsing a string` : outil find_troubleshooting_steps.
5. Une question hors sujet, pour observer comment l'assistant signale le manque de sources.

Préparer des captures d'écran au cas où le réseau ou l'API échoue.

## Questions probables du jury
- Pourquoi une recherche hybride ? BM25 trouve les noms exacts, les embeddings les reformulations.
- Pourquoi RRF ? Il combine des rangs, sans comparer des scores d'échelles différentes.
- Que mesurent Recall@5 et MRR ? La présence du bon module dans les 5 premiers, et son rang.
- Rôle de MCP ? Exposer les outils par un protocole standard, séparé de l'agent.
- Rôle de LangGraph ? Enchaîner routage, appel d'outil et génération avec un état partagé.
- Pourquoi les scores en français sont-ils faibles ? Le corpus est en anglais.
