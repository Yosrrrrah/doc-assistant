# Assistant de documentation technique versionnée (Python 3.12 / 3.13)

## Page de titre

**Nom :** [nom]  
**Formation :** [formation]  
**Encadrant :** [encadrant]  
**Date :** 17 décembre 2026  
**Longueur :** environ 7 pages, selon la mise en page

---

## 1. Résumé

Ce projet est un assistant de consultation de la documentation Python. Il aide à trouver une réponse adaptée à Python 3.12 ou 3.13. Il indexe des pages de la documentation CPython, récupère des passages pertinents et les transmet à un agent qui formule une réponse avec des citations.

La recherche combine BM25 et des embeddings stockés dans ChromaDB. La fusion utilise Reciprocal Rank Fusion (RRF) et filtre les documents selon la version choisie. Un agent LangGraph appelle un serveur MCP qui expose trois outils : recherche documentaire, comparaison de versions et recherche de dépannage. Une interface Streamlit présente la réponse et des liens vers les pages sources.

L’indexation exécutée a produit 12 183 passages. Sur le benchmark de 68 questions, BM25 obtient de meilleurs résultats que l’hybride en anglais et un meilleur MRR en dépannage. L’hybride obtient de meilleurs résultats en français. La pondération de BM25 augmente les résultats anglais, mais dégrade le français pour les poids testés supérieurs à 1. Aucun poids alternatif n’est retenu à ce stade.

## 2. Problématique et objectifs

La documentation Python évolue entre les versions. Une instruction valide pour Python 3.13 peut ne pas s’appliquer à Python 3.12. Le besoin est donc de retrouver des passages documentaires associés à une version précise, puis de répondre en indiquant les sources.

Les objectifs réalisés dans le code sont :

- ingérer les pages de documentation des versions 3.12 et 3.13 ;
- associer à chaque passage sa version, son module et son origine ;
- rechercher avec BM25 et, lorsque la recherche dense est activée, avec des embeddings ;
- router la question vers un outil MCP approprié ;
- générer une réponse à partir des passages récupérés et y placer des références ;
- permettre à l’utilisateur de choisir la version dans Streamlit.

Le projet cible les versions de la documentation, pas une analyse de l’interpréteur Python installé sur la machine. Le fichier [`pyproject.toml`](../pyproject.toml) déclare toutefois `requires-python >=3.10`, alors que le titre et le contenu du projet mettent en avant Python 3.12 et 3.13. Cette différence est à vérifier.

## 3. Données, ingestion et métadonnées

Le module [`ingest.py`](../src/docassistant/ingest.py) télécharge les archives CPython depuis GitHub pour les branches `3.12` et `3.13`. Il examine les répertoires `library`, `tutorial`, `howto` et `whatsnew`, puis conserve les fichiers RST.

Le découpage reconnaît un titre RST à partir de sa ligne de soulignement. Le corps est séparé en morceaux d’au plus 2 500 caractères. L’exécution d’ingestion mesurée a produit **12 183 passages** au total pour les deux versions.

Chaque passage contient notamment :

- un identifiant construit à partir de la version, de la page, de la section et de la position du morceau ;
- la version (`3.12` ou `3.13`), le module, le titre et le texte ;
- l’URL de la page de documentation ;
- les changements reconnus par une expression régulière : `versionadded`, `versionchanged`, `versionremoved` et certaines directives de dépréciation.

Les passages sont écrits dans `data/chunks.jsonl`. Si `USE_DENSE=1`, les vecteurs et documents sont aussi enregistrés dans une collection ChromaDB persistante nommée `docs_multi`, sous `data/chroma`. Les embeddings sont calculés localement avec FastEmbed et le modèle `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, par lots de 32 pour l’embedding et de 200 passages pour l’indexation Chroma.

Les branches GitHub utilisées sont mobiles : le code ne mémorise pas le commit exact de CPython téléchargé. Une réindexation ultérieure peut donc produire un corpus différent. La date d’ingestion et la révision source devraient être conservées pour rendre les mesures reproductibles.

## 4. Architecture

L’ingestion et la consultation sont deux chemins distincts. L’ingestion prépare les passages et l’index dense. À l’exécution, Streamlit appelle l’agent LangGraph, qui communique avec le serveur MCP en stdio.

```mermaid
flowchart LR
    CPython[Documentation CPython 3.12 / 3.13]
    Ingest[Ingestion RST]
    JSONL[(data/chunks.jsonl)]
    Embed[FastEmbed]
    Chroma[(ChromaDB : docs_multi)]

    User[Utilisateur]
    UI[Interface Streamlit]
    Graph[Agent LangGraph]
    Router[Routeur par règles]
    Client[Client MCP stdio]
    Server[Serveur MCP]
    Tools[3 outils MCP]
    Retrieval[BM25 + embeddings + RRF]
    Context[Passages récupérés]
    LLM[LLM Groq]

    CPython --> Ingest
    Ingest --> JSONL
    Ingest --> Embed --> Chroma
    User --> UI --> Graph
    Graph --> Router --> Client --> Server --> Tools
    Tools --> Retrieval
    JSONL --> Retrieval
    Chroma --> Retrieval
    Retrieval --> Context --> LLM --> UI
```

Le stockage documentaire et la collection vectorielle sont locaux. La génération dépend d’un accès à Groq lorsque la clé et le modèle sont configurés. Le client MCP démarre le serveur en sous-processus stdio pour l’appel d’outil, puis ferme cette session.

## 5. Recherche : BM25, embeddings, fusion RRF et filtre de version

Dans [`retrieval.py`](../src/docassistant/retrieval.py), BM25 indexe les termes issus du module, du titre et du texte. Le module est répété dans le texte d’indexation. La tokenisation passe en minuscules, utilise les caractères ASCII `[a-z0-9_]` et retire une liste de mots vides anglais.

La recherche dense interroge Chroma avec une contrainte sur la version. BM25 est également calculé sur le corpus déjà filtré par version. Les deux méthodes produisent chacune jusqu’à 30 résultats candidats. Lorsque la recherche dense est active, RRF fusionne leurs rangs sans comparer leurs scores bruts. Le paramètre de fusion RRF vaut 60 ; la recherche renvoie par défaut les cinq premiers passages.

Le poids BM25 a été ajouté à RRF sous la forme `bm25_weight`. Il multiplie la contribution BM25 `1 / (60 + rang + 1)` ; les autres listes gardent un poids de 1. La valeur par défaut reste 1.0, ce qui conserve le comportement de référence. L’expérience a comparé 1, 2, 3 et 5 avec `USE_DENSE=1`. Aucun poids alternatif n’est appliqué par défaut en attendant validation.

Le filtrage de version est une protection importante contre les réponses fondées sur une documentation d’une autre version. Il ne garantit toutefois pas, à lui seul, que le passage récupéré répond précisément à la question.

## 6. Agent LangGraph, serveur MCP et les trois outils

L’agent de [`agent.py`](../src/docassistant/agent.py) construit un graphe à trois étapes : routage, appel d’outil, puis génération.

Le routeur applique des règles textuelles :

- il détecte les chaînes `3.12` et `3.13` ;
- il choisit la comparaison si les deux versions apparaissent ou si la question contient des termes comme « compare », « différence » ou « chang » ;
- il choisit le dépannage si la question contient un nom d’erreur reconnu, `traceback` ou `erreur` ;
- il choisit sinon la recherche documentaire.

Le serveur [`mcp_server.py`](../src/docassistant/mcp_server.py) expose les trois outils suivants :

1. **`search_documentation`** : recherche les passages d’une version donnée ;
2. **`compare_versions`** : rassemble des passages de 3.12 et 3.13, des passages associés aux changements balisés et jusqu’à deux passages de `whatsnew` ;
3. **`find_troubleshooting_steps`** : recherche à partir du message d’erreur, enrichi des termes `error`, `exception` et `raised`.

Le routage repose sur des mots-clés et expressions régulières ; ce n’est pas un classifieur sémantique. Les règles et les termes sont donc susceptibles de manquer des formulations inattendues.

## 7. Génération et citations

L’agent transmet au modèle jusqu’à huit passages. Le contexte fourni au modèle contient, pour chaque passage, une référence numérique, sa version, son module, son titre et au plus 1 200 caractères de texte.

La consigne actuelle demande de répondre dans la langue de la question, de s’appuyer uniquement sur les sources, de citer chaque affirmation avec `[n]` et de préciser la version. Elle demande aussi de signaler les sources insuffisantes.

Le modèle est créé par `ChatGroq`, avec `LLM_MODEL` configurable et la valeur par défaut `openai/gpt-oss-120b`. La température est fixée à 0 et la limite à 1 500 tokens. Si la clé n’est pas disponible, le chemin de l’agent renvoie le premier passage comme extrait plutôt qu’une réponse générée. Le script d’évaluation de génération, lui, construit le juge dès le départ et échoue si Groq n’est pas configuré.

Dans l’interface, les passages sont affichés sous forme de liens vers les pages documentaires. Les liens pointent vers la page, pas vers une ancre précise de section.

## 8. Interface Streamlit

L’application [`streamlit_app.py`](../app/streamlit_app.py) présente un champ de question et un sélecteur de version. La version 3.13 est sélectionnée par défaut. Après une réponse, elle affiche le texte généré, l’outil MCP utilisé, la version détectée et des liens vers les passages récupérés.

Le test de l’interface dans [`test_app.py`](../tests/test_app.py) vérifie que l’application répond à une question sur TOML sans exception et qu’un lien vers `docs.python.org` apparaît. Ce test est conditionné à la présence des données ingérées.

## 9. Évaluation : méthode, résultats et pondération

Le fichier [`evaluate.py`](../benchmark/evaluate.py) mesure la pertinence au niveau du module attendu. **Recall@5** compte une question comme trouvée si le module attendu apparaît parmi les cinq premiers résultats. Le **MRR** est l’inverse du rang du premier passage de ce module ; une absence dans le top 5 contribue zéro.

Le benchmark contient 52 questions anglaises, 8 françaises et 8 de dépannage. Les résultats BM25 et hybrides ci-dessous sont ceux mesurés avec le benchmark du projet ; « hybride » correspond au poids BM25 de référence, 1.

| Catégorie | n | BM25 Recall@5 | BM25 MRR | Hybride Recall@5 | Hybride MRR |
|---|---:|---:|---:|---:|---:|
| Anglais | 52 | 0,904 | 0,693 | 0,750 | 0,582 |
| Français | 8 | 0,375 | 0,292 | 0,625 | 0,417 |
| Dépannage | 8 | 0,875 | 0,812 | 0,875 | 0,781 |

La comparaison des poids a été exécutée avec `USE_DENSE=1`. Les colonnes indiquent Recall@5 / MRR.

| Poids BM25 | Anglais (n=52) | Français (n=8) | Dépannage (n=8) |
|---:|---:|---:|---:|
| 1 | 0,750 / 0,582 | 0,625 / 0,417 | 0,875 / 0,781 |
| 2 | 0,769 / 0,619 | 0,375 / 0,375 | 0,875 / 0,781 |
| 3 | 0,769 / 0,630 | 0,375 / 0,375 | 0,875 / 0,781 |
| 5 | 0,827 / 0,657 | 0,375 / 0,375 | 0,875 / 0,812 |

Les résultats ne montrent pas une supériorité uniforme de la recherche hybride. À poids 1, BM25 seul est meilleur en anglais pour les deux mesures et a un MRR supérieur en dépannage ; l’hybride est meilleur en français. Augmenter le poids BM25 améliore les mesures anglaises dans ces essais, mais le Recall@5 français tombe de 0,625 à 0,375 pour les poids 2, 3 et 5. Les groupes français et dépannage ne comptent que huit questions chacun.

La fidélité historique fournie pour le projet est **0,70 sur 10 questions**, soit sept verdicts positifs sur dix. Le script envoie la réponse et ses sources au même modèle configuré que celui du générateur et demande un verdict `YES` ou `NO`. Cette mesure a été faite avant le changement de consigne de langue, si ce changement a été effectué ; elle ne mesure donc pas nécessairement la consigne actuelle. Elle n’a pas été recalculée pour ce rapport. Le script impose en outre une pause de 60 secondes dans sa boucle d’évaluation.

La dernière exécution de `python -m pytest -q` après l’ajout du poids BM25 a réussi : **6 tests passés**. Cette validation porte sur le code et l’interface, pas sur la qualité sémantique des citations.

## 10. Analyse des échecs

Les résultats français varient fortement selon la fusion et le poids. Le corpus ingéré est la documentation CPython, principalement en anglais, et le tokenizer du code utilise une expression ASCII qui ne préserve pas directement les caractères accentués. Ces éléments peuvent contribuer aux résultats observés, mais les mesures ne démontrent pas à elles seules une relation causale.

Le score historique de fidélité signifie que trois réponses sur dix n’ont pas reçu un verdict positif du juge. Le rapport de mesure disponible ne fournit pas le détail des affirmations concernées. Le script actuel affiche des verdicts, mais il n’enregistre pas un rapport structuré reliant chaque affirmation à un passage. Il n’est donc pas possible de nommer ici des affirmations précises non soutenues sans relancer et examiner ces réponses.

Lors d’une exécution antérieure de `evaluate.py --generation`, Groq a levé une erreur parce qu’aucune clé API n’était alors disponible dans l’environnement. Cette tentative n’a produit aucun nouveau score de fidélité. Le résultat historique de 0,70 rapporté ci-dessus est distinct de cet essai interrompu.

## 11. Limites et perspectives

Les limites directement visibles dans le code ou les mesures sont :

- le benchmark est petit, particulièrement en français et en dépannage ;
- l’évaluation de la recherche porte sur le module attendu, pas sur la pertinence complète de chaque passage ;
- les questions du benchmark ne constituent pas un jeu de validation indépendant de l’optimisation des poids ;
- le tokenizer est ASCII et la liste de mots vides est anglaise ;
- le routeur repose sur des mots-clés et des expressions régulières ;
- les directives RST ne sont pas interprétées comme une structure complète ; seules certaines balises de version sont extraites par expression régulière ;
- les sources viennent de branches mobiles et leur commit n’est pas enregistré ;
- le juge de fidélité utilise le même modèle configuré que le générateur ;
- le processus MCP est relancé pour chaque appel ;
- les citations ciblent des pages, pas des sections.

Les pistes suivantes ne sont pas des fonctionnalités réalisées : constituer un jeu de validation indépendant et plus équilibré en langues, tester une tokenisation Unicode, enregistrer les révisions exactes du corpus, évaluer la fidélité avec une référence humaine ou un juge indépendant, ajouter des liens d’ancre et conserver le serveur MCP actif entre les questions. La valeur BM25 supérieure à 1 reste également à valider avant de la choisir comme défaut.

## 12. Conclusion

Le projet réunit une ingestion documentaire versionnée, une recherche BM25 et vectorielle, une fusion RRF, trois outils MCP, un agent LangGraph et une interface Streamlit. Le filtre de version et les métadonnées fournissent une base claire pour retrouver des sources pertinentes et afficher leur origine.

Les mesures confirment que les résultats dépendent de la langue, de la catégorie et du poids de fusion. BM25 seul est meilleur dans certaines catégories ; l’hybride l’est dans d’autres. Les essais de pondération montrent un compromis entre l’anglais et le français, sans justifier un poids supérieur à 1 comme valeur par défaut avant validation sur des questions indépendantes.

## Annexe : installation et commandes

Depuis la racine du projet, sous Windows :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
python -m docassistant.ingest
python -m pytest -q
python benchmark/evaluate.py
python benchmark/evaluate.py --generation
streamlit run app/streamlit_app.py
```

La génération et son évaluation nécessitent une clé Groq fournie localement par configuration. Le contenu de cette clé ne doit pas être placé dans le code ou dans le rapport.

## Points à vérifier

- Remplacer `[nom]`, `[formation]` et `[encadrant]` par les informations réelles.
- Confirmer que l’estimation de sept pages correspond à la mise en page finale.
- Confirmer la date et la version exacte de la consigne de langue lors de la mesure de fidélité à 0,70.
- Archiver la sortie source et le commit CPython associés aux 12 183 passages.
- Valider ou non un poids BM25 supérieur à 1 sur un jeu de questions indépendant ; le défaut reste 1.0 en attendant.
- Examiner les questions françaises ratées et les affirmations jugées non soutenues ; les sorties agrégées seules ne les identifient pas.
- Clarifier l’écart entre le titre/documentation du projet (Python 3.12/3.13) et `requires-python >=3.10` dans `pyproject.toml`.
