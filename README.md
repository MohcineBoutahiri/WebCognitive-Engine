# WebCognitive Engine

**Du corpus multi-formats au moteur de recherche sémantique et analytique.** Projet universitaire individuel consacré aux rançongiciels et à la cybersécurité des organisations.

L'application lit PDF, HTML, DOCX et TXT, extrait et nettoie leurs textes, les découpe en passages et les transforme en vecteurs. Elle propose une recherche sémantique et lexicale, un RAG local avec citations, un chat Streamlit et un dashboard analytique. **Le lien GitHub permet de consulter le travail ; il ne met pas l'application en ligne.**

> Publication privée autorisée sur `MohcineBoutahiri/WebCognitive-Engine`, à partir d’une copie séparée et d’un nouvel historique Git. Le dépôt original reste intact. Le corpus tiers, les bases et les modèles sont exclus, y compris du nouvel historique. Voir [PUBLICATION_GITHUB.md](docs/PUBLICATION_GITHUB.md).

**Tests de préparation à la publication : 89 tests ciblés réussis**, distincts des **332 tests réussis de la dernière campagne historique documentée**. Ces 89 tests ne constituent pas une nouvelle campagne globale. Détails et XML : [VALIDATION_PUBLICATION.md](docs/VALIDATION_PUBLICATION.md).

## Architecture

```mermaid
flowchart TD
    A[PDF HTML DOCX TXT] --> B[Extraction et nettoyage]
    B --> C[JSON avec provenance]
    C --> D[Chunks et embeddings locaux]
    D --> E[ChromaDB]
    U[Streamlit : question] --> F[FastAPI]
    F --> G[Recherche et contexte RAG]
    G <--> E
    G <--> H[Ollama : choix des extraits]
    G --> I[Validation du texte et des citations]
    I --> U
    C --> J[Pandas via API analytics]
    D --> J
    J --> K[Dashboard Plotly et CSV]
    E --> L[API stats : compteur vérifié]
    L --> K
```

Le parcours RAG complète les voisins vectoriels par un recouvrement lexical pondéré et le voisinage des chunks. `/search` reste vectoriel. Ollama choisit jusqu'à trois identifiants d'extraits ; le code vérifie leur texte exact, ajoute les citations et retire les sources non citées. Il peut s'abstenir. Une citation exacte ne prouve ni pertinence ni complétude.

L'historique est un affichage de session, pas une mémoire transmise au LLM. Une source PDF développée montre son extrait et sa page connue, sans lecteur intégré du fichier original. Le dashboard n'ouvre pas ChromaDB directement.

## Technologies et structure

Python 3.10 ; pdfplumber, BeautifulSoup et python-docx pour l'extraction ; Sentence-Transformers et NumPy pour les vecteurs ; ChromaDB pour la persistance ; FastAPI/Pydantic/Uvicorn pour HTTP ; Ollama et Llama 3.2 pour le modèle local ; Streamlit/httpx pour l'interface ; Pandas/Plotly pour les analyses ; Pytest et Git pour les tests et le suivi. Les versions déclarées figurent dans [requirements.txt](requirements.txt).

```text
src/ingestion, vectorization       Préparation documentaire
src/database, services, llm        Persistance, recherche et RAG
src/api, analytics                Routes et statistiques
frontend/                         Chat, sources et dashboard
scripts/                          Lanceurs, diagnostics, outils documentaires
tests/test_step2 ... test_step8    Tests automatisés
docs/                             Documentation et restitution
data/                             Données locales non distribuées dans la sélection
```

## Les huit étapes

| Étape | Réalisation et résultat documenté |
|---|---|
| 1 — Corpus | 30 documents : 12 PDF, 11 HTML, 4 DOCX, 3 TXT |
| 2 — Extraction | Lecteurs spécialisés, nettoyage, JSON et métadonnées ; 894 958 caractères |
| 3 — Vectorisation | Trois découpages ; 500/100 vectorisé, 2 768 passages de dimension 384 |
| 4 — Moteur HTTP | ChromaDB persistant, FastAPI et indexation administrative protégée |
| 5 — RAG | Recherche hybride, contexte borné, sélection Ollama et citations contrôlées |
| 6 — Interface | Chat, quatre suggestions, historique, sources, navigation et erreurs |
| 7 — Dataviz | Quatre onglets, huit graphiques, filtres, huit CSV et compteur `/stats` |
| 8 — Finalisation | Tests, intégrations, intégrité, documentation et préparation de soutenance |

## Résultats et preuves

Les rapports conservés indiquent **332 tests réussis le 26 novembre 2026**, sans échec, erreur ni ignoré. La révision RAG rapporte **13 réponses satisfaisantes sur les mêmes 16 questions connues**, contre 3 initialement ; trois restent partielles. Les trois négatifs s'abstiennent. Les campagnes successives se recouvrent et ne s'additionnent pas.

L'audit de publication recompte les 30 JSON, 894 958 caractères et les chunks des trois configurations : **4 526 / 2 768 / 1 672**. Le manifeste 500/100 déclare une dimension de **384**. Le rapport et la capture historique documentent une collection complète de **2 768 vecteurs** ; aucun client ChromaDB n'est ouvert pour cet audit.

**Le dossier historique `reports/` a disparu de l'état local présent.** Le XML des 332 tests et les traces originales RAG ne sont donc plus disponibles pour une nouvelle vérification directe. Ces résultats restent historiques, attribués au rapport ; ils ne sont pas annoncés comme une nouvelle campagne. Voir le [bilan de publication](docs/VALIDATION_PUBLICATION.md).

## Captures authentiques

Les images sont extraites du rapport universitaire conservé, sans fabriquer de réponse. Leur [provenance](docs/publication_assets/captures_provenance.json) indique les pages sources. La refonte date du 16 novembre ; la capture du KPI corrigé du 26 novembre. Certains anciens libellés restent visibles.

![Accueil Streamlit](docs/publication_assets/accueil.png)

![Chat avec citations](docs/publication_assets/chat_citations.png)

![Référence PDF développée](docs/publication_assets/source_pdf.png)

![Dashboard et KPI de la recette historique](docs/publication_assets/dashboard.png)

![Graphiques lexicaux](docs/publication_assets/mots_cles.png)

## Installation

Prérequis : Python 3.10, Git, PowerShell, Ollama, modèles et données préparés, ressources matérielles suffisantes. **L'installation complète sur une machine neuve n'a pas été validée.** Cloner le dépôt depuis son URL réelle après publication, puis se placer à sa racine.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Installer Ollama depuis sa distribution officielle. Télécharger le modèle est une opération initiale explicite sur la machine du lecteur, non effectuée par cet audit :

```powershell
ollama pull llama3.2:latest
ollama list
```

Préparer également le modèle d'embedding `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` dans son cache local. Les étapes et réserves figurent dans [INSTALLATION_DONNEES.md](docs/INSTALLATION_DONNEES.md). Aucun modèle n'est distribué avec Git.

### Données et ChromaDB

Le corpus tiers, les JSON, les chunks, les embeddings et la base sont exclus de la sélection proposée. L'[inventaire des sources](docs/publication_assets/inventaire_sources.csv) fournit noms, empreintes et URL canoniques retrouvées ; il n'accorde aucun droit de redistribution. La démonstration demande une remise autorisée d'artefacts cohérents et d'une **copie** de la base placée sous `data/demo_chroma`.

Un clone seul permet de lire le code et les documents, mais ne suffit pas à retrouver les réponses du corpus universitaire. Ne pas reconstruire ou réindexer la base de référence pour essayer l'application.

### Démarrer séparément les trois services

Terminal 1, uniquement si Ollama n'est pas déjà actif :

```powershell
ollama serve
```

Terminal 2, depuis la racine et après préparation des artefacts autorisés :

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:WEBCOGNITIVE_ALLOW_INDEX = '0'
$env:WEBCOGNITIVE_LLM_MODEL = 'llama3.2:latest'
$env:WEBCOGNITIVE_OLLAMA_URL = 'http://127.0.0.1:11434'
.\.venv\Scripts\python.exe scripts/run_step4.py --mode serve --port 8000 --db data/demo_chroma --artifacts data/vectorized/size_500_overlap_100 --collection webcognitive_500_100
```

Terminal 3 :

```powershell
$env:WEBCOGNITIVE_API_URL = 'http://127.0.0.1:8000'
$env:WEBCOGNITIVE_API_TIMEOUT = '180'
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Application : `http://127.0.0.1:8501` ; Swagger : `http://127.0.0.1:8000/docs`. Arrêt au premier plan par `Ctrl+C`. `scripts/start_local.py --db data/demo_chroma` est une alternative pour une copie existante et des ports libres. Vérifier l'URL d'API affichée dans la sidebar.

`/index` reste désactivé ; son refus 403 est prévu. L'exemple [.env.example](.env.example) ne contient aucun secret et n'est pas chargé automatiquement par PowerShell. Aucun déploiement public de FastAPI, ChromaDB ou Ollama n'est proposé.

## Utilisation

Choisir **Assistant IA**, saisir une question puis développer les références pour voir document, page disponible, passage et identifiant. « Nouvelle conversation » efface l'historique de session. Une panne de service et une abstention documentaire sont distinctes.

Choisir **Dashboard** pour les quatre onglets, les filtres et les CSV. « Actualiser les analyses » purge les caches sans effacer les filtres. Les vecteurs restent un total global vérifié par `/stats`, indépendant de la sélection ; si le compteur n'est pas vérifiable, il affiche « Non disponible ».

## Tests

Sans corpus réel ni modèles :

```powershell
New-Item -ItemType Directory -Force .test-runs | Out-Null
.\.venv\Scripts\python.exe -m pytest -q tests/test_step6/test_api_client.py tests/test_step6/test_chat_controller.py tests/test_step6/test_sources.py tests/test_step7/test_session_cache.py tests/test_step7/test_analysis.py tests/test_step8/test_exports.py -m "not integration" --deselect=tests/test_step8/test_exports.py::test_export_matches_filtered_document_values --basetemp=.test-runs/unit-publication
```

Cette sélection exclut explicitement les deux cas nécessitant les artefacts documentaires non publiés. La reprise des 89 cas dans le clone sans données donne 87 réussites et deux échecs pour absence de JSON ; les 89 réussites de préparation ont été obtenues dans le projet disposant de ces artefacts.

Pour la campagne complète, après préparation des données et modèles dans une copie de travail :

```powershell
New-Item -ItemType Directory -Force reports | Out-Null
New-Item -ItemType Directory -Force .test-runs | Out-Null
$env:HF_HUB_OFFLINE = '1'
$env:WEBCOGNITIVE_REAL_MODEL = '1'
$env:WEBCOGNITIVE_REAL_RAG = '1'
$env:WEBCOGNITIVE_REAL_FRONTEND = '1'
$env:WEBCOGNITIVE_FRONTEND_REPORT = 'reports/frontend_validation.json'
.\.venv\Scripts\python.exe -m pytest -q --basetemp=.test-runs/complete-publication --junitxml=reports/pytest.xml
```

Pytest peut vider `--basetemp` : réserver ces dossiers aux tests. Sans les activations explicites, certaines intégrations sont ignorées. Les résultats d'une reproduction doivent être distingués des 332 réussites historiques.

## Documentation et limites

- [Choix et inventaire de publication](docs/PUBLICATION_GITHUB.md).
- [Guide des données et modèles](docs/INSTALLATION_DONNEES.md).
- [Cahier des charges, explication et rapports PDF](docs/publication/README.md).
- [État actuel des validations](docs/VALIDATION_PUBLICATION.md).

Limites : trois réponses RAG partielles, extraits parfois redondants, évaluation sur un petit jeu connu, pas d'OCR, installation neuve non entièrement validée et artefacts à préparer séparément. Les anciens guides et captures supprimés ne sont pas déclarés disponibles.

Aucune licence du code n'est définie. Les licences des modèles et les droits du corpus restent distincts ; une visibilité privée ne suffit pas à autoriser leur redistribution.

## Régénération du rapport universitaire

Le [rapport PDF final](docs/publication/rapport-WebCognitive.pdf) reste consultable. Son générateur historique `build_university_final_report.py` et son module `report_final_content.py` sont exclus de cette livraison : le module contient des informations locales personnelles et la génération nécessite des preuves historiques absentes. L'import des dépendances a réussi dans une copie isolée ; l'exécution s'est arrêtée sur `reports/final_report_20261128/verified_facts.json` absent. Aucun document existant n'a été écrasé. Les autres outils documentaires historiques peuvent également nécessiter des artefacts non livrés ; ils ne sont pas requis pour démarrer l'application. Le script d'export Word nécessite notamment un DOCX préparé séparément et Microsoft Word.

La sélection finale comporte **151 fichiers**, conformément à la solution de repli autorisée. Les métadonnées et empreintes de l'inventaire des sources ne constituent pas une distribution du corpus.
