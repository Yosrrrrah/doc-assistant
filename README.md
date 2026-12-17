# Assistant de documentation technique versionnée

Assistant de questions-réponses sur la documentation officielle de Python
3.12 et 3.13. Il recherche des passages, filtre les résultats par version,
puis présente une réponse avec des références vers les pages sources.

> **Précision sur les versions :** les versions 3.12 et 3.13 sont celles de la
> documentation indexée. Le paquet déclare `requires-python >=3.10` dans
> `pyproject.toml`; cela ne signifie pas que toutes les combinaisons de
> versions Python ont été testées.

## Fonctionnalités

- Ingestion des sources RST CPython pour les versions 3.12 et 3.13.
- Découpage par section, avec métadonnées de version, module, titre, URL et
  changements reconnus dans certaines directives RST.
- Recherche lexicale BM25 et recherche dense avec FastEmbed et ChromaDB.
- Filtrage par version et fusion des classements avec Reciprocal Rank Fusion
  (RRF).
- Pondération configurable du classement BM25 via `bm25_weight` dans
  `search()`; la valeur par défaut est `1.0`.
- Routage par LangGraph et trois outils exposés par un serveur MCP en stdio.
- Interface Streamlit avec choix de version, réponse, outil utilisé et liens
  vers les passages documentaires.

## Architecture

```mermaid
flowchart LR
    Docs[Documentation CPython 3.12 / 3.13] --> Ingest[Ingestion RST]
    Ingest --> JSONL[(data/chunks.jsonl)]
    Ingest --> Embed[FastEmbed]
    Embed --> Chroma[(ChromaDB docs_multi)]

    User[Utilisateur] --> UI[Streamlit]
    UI --> Agent[Agent LangGraph]
    Agent --> Router[Routeur par règles]
    Router --> MCPClient[Client MCP stdio]
    MCPClient --> MCPServer[Serveur MCP]
    MCPServer --> Tools[Outils MCP]
    Tools --> Search[BM25 + embeddings, filtres de version]
    JSONL --> Search
    Chroma --> Search
    Search --> RRF[Fusion RRF]
    RRF --> Passages[Passages cités]
    Passages --> LLM[LLM Groq]
    LLM --> UI
```

Le graphe de l’agent suit les étapes `routeur → outil MCP → génération`.
Le serveur MCP est lancé en sous-processus stdio pour chaque appel d’outil,
soit une fois par question dans le flot actuel.
Les embeddings sont calculés localement; la génération utilise l’API Groq
lorsqu’une clé est configurée.

## Prérequis

- Python 3.10 ou plus récent, conformément à `pyproject.toml`.
- Accès réseau lors de l’ingestion pour télécharger les archives CPython et le
  modèle d’embeddings si celui-ci n’est pas encore en cache.
- Une clé Groq seulement pour obtenir des réponses générées et exécuter
  l’évaluation de fidélité.

Aucun Docker ou base de données externe n’est requis. Les fichiers d’index et
le cache de modèles sont locaux.

## Installation

Depuis la racine du dépôt, crée et active un environnement virtuel.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
```

### macOS ou Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
```

## Configuration

Si `.env` n’existe pas encore, copie `.env.example` vers `.env` à la racine du
dépôt, puis renseigne les valeurs localement. Ne remplace pas un `.env`
existant : il peut déjà contenir ta configuration locale. Le fichier `.env`
est ignoré par Git; ne place jamais une clé réelle dans `.env.example`, dans
le code ou dans un commit.

Windows PowerShell :

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

macOS ou Linux :

```bash
test -f .env || cp .env.example .env
```

```dotenv
GROQ_API_KEY=your_groq_api_key_here
LLM_MODEL=openai/gpt-oss-120b
USE_DENSE=1
```

| Variable | Rôle | Défaut |
|---|---|---|
| `GROQ_API_KEY` | Authentifie les appels de génération auprès de Groq. | Aucune |
| `LLM_MODEL` | Nom du modèle utilisé par `ChatGroq`. | `openai/gpt-oss-120b` |
| `USE_DENSE` | Active la recherche dense et la fusion hybride lorsque la valeur est `1`. | `1` |

Sans `GROQ_API_KEY`, l’agent ne génère pas de réponse avec un LLM : si la
recherche trouve un passage, il en renvoie un extrait. Si aucun passage n’est
trouvé, il affiche un message indiquant qu’il n’a rien trouvé. En revanche,
`python benchmark/evaluate.py --generation` requiert une clé, car le script
crée un modèle juge.

`USE_DENSE=0` désactive les embeddings pour la recherche et l’ingestion. Ce
mode est BM25 seul; les résultats hybrides ci-dessous ont été mesurés avec
`USE_DENSE=1`.

## Ingestion des documents

Lance l’ingestion une fois avant la première recherche :

```powershell
python -m docassistant.ingest
```

Le script récupère les répertoires `library`, `tutorial`, `howto` et
`whatsnew` des branches CPython `3.12` et `3.13`. Il découpe les fichiers RST
par section, puis en fragments d’au plus 2 500 caractères. Pour chaque
fragment, il enregistre l’identifiant, la version, le nom de module (nom du
fichier sans extension), le titre, l’URL, le texte et les directives de
changement reconnues (`versionadded`, `versionchanged`, `versionremoved`,
`deprecated-removed` et `deprecated`). Il produit :

- `data/chunks.jsonl` : passages découpés, avec métadonnées et identifiants ;
- `data/chroma/` : collection persistante `docs_multi`, si `USE_DENSE=1` ;
- `data/models/` : cache local du modèle d’embeddings.

Les dossiers et fichiers générés sous `data/` sont ignorés par Git. Les
branches CPython peuvent évoluer : une nouvelle ingestion peut donc produire
un corpus différent. Lors de l’ingestion mesurée le 17 décembre 2026, le
script a produit **12 183 passages** au total; ce nombre n’est pas garanti
pour les prochaines exécutions.

## Lancer l’application

Depuis la racine du dépôt, avec l’environnement virtuel activé et après
l’ingestion :

```powershell
streamlit run app/streamlit_app.py
```

Ouvre l’adresse locale indiquée par Streamlit. Le sélecteur propose Python
3.12 et 3.13; Python 3.13 est sélectionné par défaut. Pour chaque question,
l’interface affiche la réponse, l’outil MCP utilisé, la version détectée et
des liens vers les pages des passages retenus.

## Recherche et agent

### Recherche hybride

Le corpus lexical est filtré par version avant le classement BM25. Le
tokenizer met le texte en minuscules, utilise les caractères ASCII
`[a-z0-9_]` et retire une liste de mots vides anglais. BM25 classe le nom du
module (répété deux fois dans le texte indexé), le titre et le texte.

La recherche dense interroge Chroma avec un filtre de version. Les deux
classements fournissent jusqu’à 30 candidats; RRF les fusionne avec un
paramètre de rang `k=60`. La recherche renvoie cinq passages par défaut.
Dans la fusion, `bm25_weight` multiplie la contribution du classement BM25;
les autres classements gardent un poids de `1.0`.

La pondération s’utilise directement depuis le code, par exemple :

```python
from docassistant.retrieval import search

passages = search(
    "run coroutines concurrently with a task group",
    version="3.13",
    bm25_weight=2,
)
```

Le benchmark ne propose pas d’option CLI pour changer ce poids. La valeur par
défaut reste `1.0`; les essais de poids supérieurs à 1 ont amélioré les
mesures anglaises mais diminué les résultats français. Ils ne justifient pas
un changement de défaut sans validation indépendante.

### Routage et outils MCP

Le routeur de `src/docassistant/agent.py` applique des règles textuelles :

- question comparative si les deux versions sont mentionnées ou si des termes
  de comparaison reconnus apparaissent ;
- dépannage si la question contient un nom d’erreur reconnu, `traceback` ou
  `erreur` ;
- recherche documentaire dans les autres cas.

Le serveur `src/docassistant/mcp_server.py` expose :

1. `search_documentation(query, version)` : recherche documentaire dans une
   version ;
2. `compare_versions(query, old="3.12", new="3.13")` : rassemble des
   passages des deux versions, des changements balisés et des passages de
   `whatsnew` ;
3. `find_troubleshooting_steps(error, version)` : recherche des passages
   liés à une erreur.

Le routeur est basé sur des mots-clés et expressions régulières; il ne
comprend pas toutes les formulations possibles. Les liens de citation
pointent vers la page documentaire, pas vers une ancre de section.

L’agent lance le serveur lui-même. Pour le démarrer séparément, depuis la
racine du dépôt et après l’ingestion :

```powershell
python -m docassistant.mcp_server
```

Il communique sur `stdio` en tant que serveur MCP, et non via un port HTTP.

### Réponse et citations

L’agent fournit au modèle jusqu’à huit passages, avec au plus 1 200 caractères
de texte par passage dans le contexte. La consigne demande de répondre dans
la langue de la question, d’utiliser les sources, de citer les affirmations
avec `[n]`, de préciser la version et de signaler les sources insuffisantes.
L’interface affiche les passages sous forme de liens.

Le modèle d’embeddings est
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, chargé par
FastEmbed et mis en cache dans `data/models/`. Le modèle génératif par défaut
est `openai/gpt-oss-120b`, appelé via `ChatGroq`, avec une température de 0
et une limite de 1 500 tokens. `LLM_MODEL` peut remplacer le modèle
génératif.

## Tests

Après l’installation, lance la suite complète :

```powershell
python -m pytest -q
```

Le test de l’interface nécessite les données d’ingestion; il est ignoré si
`data/chunks.jsonl` n’existe pas. Les tests ne valident pas à eux seuls la
fidélité sémantique de chaque réponse ou citation.

## Évaluation

Le benchmark se trouve dans `benchmark/`. Il contient 52 questions anglaises,
8 françaises et 8 de dépannage. Recall@5 considère une question trouvée si le
module attendu apparaît parmi les cinq premiers; MRR mesure le rang de ce
module. Ces métriques évaluent le module, pas la pertinence complète de
chaque affirmation.

Lance les mesures de recherche :

```powershell
python benchmark/evaluate.py
```

Avec `USE_DENSE=1` (valeur par défaut), cette commande affiche les résultats
BM25 et hybrides pour les catégories `en`, `fr` et `depannage`. Avec
`USE_DENSE=0`, elle affiche BM25 seul.

### Résultats de recherche mesurés

Mesure du 17 décembre 2026, poids BM25 égal à 1 pour l’hybride. Chaque cellule
indique Recall@5 / MRR.

| Catégorie | n | BM25 seul | Hybride |
|---|---:|---:|---:|
| Anglais | 52 | 0,904 / 0,693 | 0,750 / 0,582 |
| Français | 8 | 0,375 / 0,292 | 0,625 / 0,417 |
| Dépannage | 8 | 0,875 / 0,812 | 0,875 / 0,781 |

La recherche hybride n’est pas meilleure dans toutes les catégories. Les
questions françaises et de dépannage sont peu nombreuses; ces résultats
doivent être interprétés avec cette limite.

### Essais de poids BM25

Essais réalisés avec `USE_DENSE=1`; chaque cellule indique Recall@5 / MRR.

| Poids BM25 | Anglais (n=52) | Français (n=8) | Dépannage (n=8) |
|---:|---:|---:|---:|
| 1 | 0,750 / 0,582 | 0,625 / 0,417 | 0,875 / 0,781 |
| 2 | 0,769 / 0,619 | 0,375 / 0,375 | 0,875 / 0,781 |
| 3 | 0,769 / 0,630 | 0,375 / 0,375 | 0,875 / 0,781 |
| 5 | 0,827 / 0,657 | 0,375 / 0,375 | 0,875 / 0,812 |

### Fidélité de génération

Une mesure historique a obtenu une fidélité de **0,70 sur 10 questions**.
Le juge utilise le même modèle configuré que le générateur et évalue si les
affirmations de chaque réponse sont soutenues par les passages. Cette mesure
a été obtenue avant le changement de la consigne de langue. Elle ne constitue
pas une évaluation du comportement actuel. Le benchmark appelle l’API Groq
et attend 60 secondes entre les questions; il peut donc prendre plusieurs
minutes et consommer des tokens.

Lance cette mesure séparément :

```powershell
python benchmark/evaluate.py --generation
```

La génération est effectuée sur les dix premières questions du fichier
`benchmark/questions.jsonl`. Une clé `GROQ_API_KEY` valide est requise.

Les détails de l’architecture et de l’analyse sont dans
[`docs/rapport_final.md`](docs/rapport_final.md), et le schéma général dans
[`docs/architecture.md`](docs/architecture.md).

## Arborescence utile

```text
app/                    Interface Streamlit
benchmark/              Questions et script d’évaluation
docs/                   Architecture, présentation et rapport final
src/docassistant/
  agent.py               Graphe LangGraph, routage et génération
  config.py              Versions et configuration
  ingest.py              Téléchargement et indexation des documents
  mcp_server.py          Serveur MCP et outils
  models.py              Embeddings et client Groq
  retrieval.py           BM25, ChromaDB et fusion RRF
tests/                   Tests du cœur et de l’interface
data/                    Données générées et cache local (ignorés par Git)
```

## Limites connues

- Le benchmark est petit et sa pertinence est mesurée au niveau du module.
- Le corpus est principalement en anglais; le tokenizer et la liste de mots
  vides sont orientés vers l’anglais.
- Le routage utilise des règles textuelles.
- Le processus MCP est relancé pour chaque question, ce qui ajoute du délai.
- L’ingestion suit des branches CPython mobiles et ne sauvegarde pas leur
  identifiant de commit.
- Les directives RST ne sont pas analysées comme une structure complète.
- La fidélité de génération est évaluée par le même modèle que le générateur.
- La pondération BM25 supérieure à 1 n’a pas été validée sur un jeu
  indépendant.
