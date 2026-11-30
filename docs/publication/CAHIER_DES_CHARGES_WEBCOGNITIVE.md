> Copie pour consultation GitHub : chemins personnels neutralisés ; liens historiques indisponibles signalés. L'original local est conservé.

# Cahier des charges — WebCognitive Engine

**Du corpus multi-formats au moteur de recherche sémantique et analytique**

Version documentaire du **29 novembre 2026** — projet universitaire individuel. Ce cahier consolide les besoins et leurs critères de réception. Il a été rédigé après le développement : il distingue les exigences retrouvées, les précisions successives et l'état observé, sans transformer les résultats obtenus en obligations initiales.

**Étudiant, université, formation, module, enseignant encadrant, année universitaire et date de remise : À compléter.** Aucun nom d'établissement ou de personne n'est déduit du chemin du projet.

## Table des matières

1. [Présentation du projet](#partie-1)
2. [Analyse des besoins](#partie-2)
3. [Périmètre du projet](#partie-3)
4. [Architecture technique](#partie-4)
5. [Organisation en huit étapes](#partie-5)
6. [Exigences sur les données](#partie-6)
7. [Exigences de l'interface utilisateur](#partie-7)
8. [Sécurité et contraintes](#partie-8)
9. [Stratégie de tests et validation](#partie-9)
10. [Livrables attendus](#partie-10)
11. [Planification et jalons](#partie-11)
12. [Risques du projet](#partie-12)
13. [Critères de réussite et réception](#partie-13)
14. [Matrice de traçabilité](#partie-14)
15. [Conclusion](#partie-15)

<a id="partie-1"></a>
## 1. Présentation du projet

### 1.1 Informations générales

| Rubrique | Identification |
|---|---|
| Nom | WebCognitive Engine |
| Nature | Projet universitaire individuel |
| Domaine | Intelligence artificielle, NLP, recherche documentaire et analyse de données |
| Thématique | Rançongiciels et cybersécurité des organisations |
| Exécution | Locale, environnement Windows/PowerShell effectivement utilisé |
| Langage et composants | Python, Sentence-Transformers, ChromaDB, FastAPI, Ollama, Streamlit, Pandas, Plotly, Pytest et Git |
| Document de référence | Présent cahier des charges consolidé ; exigences d'origine identifiées ci-dessous |

Le **NLP** est le traitement automatique du langage naturel. Le **RAG** associe une recherche documentaire à un modèle de langage pour produire une réponse à partir d'informations retrouvées. Le **corpus** est l'ensemble des documents consultables. Ces notions désignent les fonctions du système, sans présumer de la qualité de chaque réponse.

### 1.2 Contexte

Les organisations disposent de ressources utiles réparties entre rapports PDF, pages HTML enregistrées, documents Word et fichiers texte. Leur consultation manuelle est longue. Une recherche par mots exacts peut manquer un passage qui utilise une autre formulation. Dans le domaine des rançongiciels, les réponses doivent en outre conserver leur provenance et les réserves des documents.

Le projet vise une application locale de consultation, accompagnée d'analyses du corpus. La traçabilité est essentielle : l'utilisateur doit pouvoir distinguer une réponse étayée, une information insuffisante et un service indisponible.

### 1.3 Problématique

**Comment concevoir une application locale capable de traiter des documents hétérogènes, d'effectuer des recherches sémantiques et de fournir des réponses documentées en langage naturel ?**

### 1.4 Objectif général

Développer une application permettant d'extraire, d'organiser, d'indexer, de rechercher et d'analyser des informations issues de documents, avec une interface compréhensible et des références vérifiables.

### 1.5 Objectifs spécifiques

Les objectifs sont de constituer un corpus cohérent ; extraire et nettoyer les quatre formats ; découper et vectoriser les textes ; conserver les vecteurs et métadonnées ; rechercher des passages ; construire des réponses avec un modèle local ; vérifier les citations et permettre l'abstention ; proposer une interface conversationnelle et un dashboard ; tester, documenter et préparer la restitution universitaire.

La conception doit préserver les originaux et permettre d'expliquer le cheminement des données. L'amélioration du classement ne doit pas effacer les résultats initiaux ou changer les références d'évaluation pour augmenter artificiellement les scores.

### 1.6 Sources, provenance et portée normative

Les codes suivants identifient l'origine des exigences. Ils ne constituent pas une affirmation d'approbation formelle par un enseignant.

| Code | Source retrouvée | Portée |
|---|---|---|
| I | Cadrage historique (référence historique non jointe), projet voisin consulté en lecture seule | Corpus de 30 à 50 documents français, quatre formats, cohérence, exploitation textuelle, solutions open source, fonctionnement local, traçabilité, absence d'API cloud payante, Git et préservation des originaux |
| S2–S8 | Missions successives de l'utilisateur, étapes 2 à 8, pièces jointes inspectées | Exigences détaillées d'extraction, vectorisation, API, RAG, interface, Dataviz et recette |
| A | Demandes ultérieures et validations de correction `/index`, qualité RAG, UI/UX et KPI | Précisions ou extensions intervenues pendant le projet |
| R | Présente consolidation | Reformulation en exigences identifiées, priorités et procédures de réception ; aucune nouvelle obligation professorale supposée |

Les pièces S2–S8 correspondent aux demandes intitulées « Pipeline de Parsing et Prétraitement », « Chunking et Vectorisation locale », « Indexation vectorielle ChromaDB et Back-end REST », « Recherche sémantique et RAG », « Interface Web Conversationnelle », « Module de Dataviz » et « Finalisation ». Elles ont été relues dans les pièces jointes de la session. Elles ne sont pas ajoutées au corpus de cybersécurité.

**Limite de provenance :** aucun document professoral autonome détaillant intégralement les huit étapes n'a été retrouvé dans ce dépôt. Le cadrage I est prioritaire pour ce qu'il énonce, mais sa liste d'étapes futures est plus courte. Le découpage actuel en huit étapes est confirmé par les missions successives ; son attribution à un cahier professoral complet serait injustifiée. Le DOCX `04_ANSSI_Simulation_Cahier_des_charges.docx` du corpus porte sur un exercice de crise : ce n'est pas le cahier des charges informatique.

Les nombres 2 768, 384, 332 ou 13/16 sont des observations datées ou des caractéristiques techniques précisées ensuite. Ils ne deviennent pas des objectifs chiffrés du cadrage initial. La plage **30 à 50 documents**, en revanche, figure bien dans I.

<a id="partie-2"></a>
## 2. Analyse des besoins

### 2.1 Besoins fonctionnels

Les priorités **Essentiel** et **Complément** sont une classification de réception proposée ici (R), pas une hiérarchie retrouvée dans une consigne professorale. Essentiel signifie nécessaire au parcours documentaire principal ; Complément désigne une fonction prévue d'usage ou d'analyse, qui reste à vérifier dans son périmètre.

Les statuts signifient : **Vérifié** sur les preuves citées ; **Partiel** quand une limite de validation demeure ; **Non testé** si la procédure complète manque. « Vérifié » ne garantit pas tous les cas possibles et n'exprime pas une réception définitive par l'utilisateur.

| ID / origine | Description attendue | Priorité | Critère d'acceptation | Vérification | Statut actuel |
|---|---|---|---|---|---|
| BF-01 / I, S2 | Exploiter PDF, HTML, DOCX et TXT en conservant les sources | Essentiel | Inventaire de 30 à 50 documents français cohérents ; formats et provenance contrôlables | Inventaire, JSON et revue documentaire | Partiel : effectifs et formats vérifiés ; droits de diffusion non établis |
| BF-02 / S2 | Extraire et nettoyer les textes dans un JSON commun | Essentiel | Quatre extracteurs ; champs obligatoires, pages disponibles et avertissements conservés ; erreurs explicites | Tests des extracteurs et des 30 originaux | Vérifié, avec limites d'extraction signalées |
| BF-03 / S3 | Découper en chunks avec chevauchement | Essentiel | Positions exactes, couverture du texte, identifiants stables ; comparaison 300/60, 500/100 et 800/160 | Tests de découpage et trois manifestes | Vérifié ; optimalité non démontrée |
| BF-04 / S3 | Transformer les passages en embeddings locaux | Essentiel | Une ligne par chunk ; valeurs finies, dimension et normalisation cohérentes avec le modèle déclaré | Tests NumPy, encodeur réel et manifeste | Vérifié pour 500/100 |
| BF-05 / S4 | Conserver vecteurs, textes et métadonnées dans une base persistante | Essentiel | Réouverture cohérente ; absence de doublons ; bundle vérifié | Tests ChromaDB et indexation isolée | Vérifié dans les bases de recette |
| BF-06 / I, S4–S5 | Rechercher à partir d'une question en français | Essentiel | `/search` renvoie des passages classés, distances et sources ; requêtes invalides refusées | Tests API et évaluation de récupération | Vérifié techniquement ; pertinence partiellement évaluée |
| BF-07 / S5, A | Construire une réponse RAG fondée sur les passages | Essentiel | Réponse ou abstention explicite ; contenu examiné par question, sans conclusion plus forte que la source | Intégration Ollama et revue documentaire | Partiel : 3 réponses sur 16 restent incomplètes |
| BF-08 / I, S5–S6, A | Fournir des citations et sources traçables | Essentiel | Extraits exacts ; identifiants issus du contexte ; seules les sources citées sont rendues ; aucune page inventée | Régressions citations et comparaison au contexte | Vérifié sur les cas couverts ; qualité sémantique distincte |
| BF-09 / S6 | Poser une question depuis une interface web | Essentiel | Envoi HTTP à `/ask`, réponse affichée, doubles envois évités, erreur compréhensible | Tests Streamlit et parcours réel | Vérifié |
| BF-10 / S6, A | Conserver l'historique de session | Complément | Messages conservés pendant la navigation ; nouvelle conversation les efface | Tests du contrôleur et de navigation | Vérifié ; aucune mémoire LLM revendiquée |
| BF-11 / S7, A | Consulter les statistiques réelles du corpus | Complément | KPI issus des données ; vecteurs affichés uniquement si `/stats` est vérifiable | Tests analytiques et recette KPI | Vérifié le 26 novembre |
| BF-12 / S7, A | Explorer des graphiques interactifs | Complément | Formats, volumes, chunks, mots et configurations concordent avec leurs tableaux | Tests Plotly et recette navigateur | Vérifié sur les vues disponibles |
| BF-13 / S7–S8, A | Filtrer et exporter les analyses prévues | Complément | Filtres conservés ; huit CSV cohérents avec la sélection et les exceptions globales ; actualisation explicite | Tests filtres, cache et exports | Vérifié |
| BF-14 / S4, A | Protéger l'administration locale de `/index` | Essentiel | Refus par défaut ; contrôles locaux et secret ; collection complète conforme vérifiée sans nouvel upsert | Tests de refus et indexation isolée | Vérifié sans activation de production |

La recherche **sémantique** compare le sens représenté par des vecteurs. Un **embedding** est une liste de nombres produite par un modèle. Un **chunk** est un passage de texte. Les chiffres observés dépendent du corpus et doivent être calculés, jamais imposés comme des compteurs constants.

### 2.2 Besoins non fonctionnels

| ID / origine | Exigence | Critère et méthode de vérification | État constaté |
|---|---|---|---|
| BNF-01 / I, S3, S5 | Fonctionnement local | Modèles locaux présents ; pas d'appel d'inférence cloud dans le parcours ; audit de configuration et intégrations hors ligne | Vérifié dans l'environnement existant |
| BNF-02 / S3–S7, A | Performance maîtrisée | Réutilisation de l'encodeur et des vecteurs, contexte borné, caches contrôlés ; compter les appels et publier les conditions des mesures | Mécanismes testés ; aucun délai universel imposé |
| BNF-03 / S2–S8 | Fiabilité et erreurs explicites | Exceptions pertinentes, logs et réponses publiques distinctes pour entrée invalide, données inaccessibles, modèle absent et panne | Tests de panne et reprise disponibles |
| BNF-04 / S2–S7 | Modularité et maintenabilité | Classes à responsabilité principale, méthodes identifiables, séparation HTTP/interface/stockage ; inspection et tests unitaires | Architecture inspectée ; pas de métrique arbitraire de couverture |
| BNF-05 / I, S2–S5 | Traçabilité et intégrité | Chemins, identifiants, pages disponibles, positions et SHA-256 vérifiables ; comparaison avant/après sur copies | Vérifié sur artefacts et campagnes documentées |
| BNF-06 / S4, S6, S8 | Sécurité adaptée à l'usage local | Administration protégée, entrées validées, contenu documentaire non exécuté, absence de secret public ; tests dédiés | Vérifié sur le périmètre local, pas audit de sécurité exhaustif |
| BNF-07 / S6–S7, A | Lisibilité et ergonomie | Navigation compréhensible, états de chargement, sources lisibles, tableaux, petits écrans et focus ; revue UI | Partiel : aucune certification d'accessibilité complète |
| BNF-08 / S8 | Reproductibilité et compatibilité | Dépendances et paramètres documentés, modèles préparés, procédure sur copie et installation propre à vérifier | Guides disponibles ; installation neuve non testée |
| BNF-09 / I, S8 | Qualité documentaire et remise | Sources des exigences, procédures, résultats datés et limites, documentation modifiable et rapport lisible | Documents présents ; identité et accord de réception à compléter |

La sécurité et la traçabilité ne sont pas mesurées par la seule présence d'un log ou d'une citation. Les tests doivent vérifier les comportements associés. Aucun objectif de temps de réponse, de mémoire, de disponibilité 24 h/24 ou de précision globale n'est ajouté faute de source initiale correspondante.

<a id="partie-3"></a>
## 3. Périmètre du projet

### 3.1 Fonctions incluses

Le périmètre comprend la préparation du corpus local, les extracteurs et JSON, les comparaisons de découpage, le bundle vectorisé retenu, le stockage persistant, les routes de recherche et de RAG, l'interface de consultation, les analyses statistiques et les moyens de validation. L'administration reste séparée du parcours utilisateur.

Les raffinements confirmés comprennent la recherche hybride du parcours RAG, les extraits exacts, la refonte de navigation, la conservation des filtres, le cache bref et le KPI vectoriel vérifié par HTTP. Ce sont des précisions S/A, pas des obligations attribuées rétroactivement au cadrage I.

### 3.2 Fonctions exclues ou non implémentées

Le cadrage exclut la dépendance à une API cloud payante. L'application actuelle ne réalise pas de réentraînement de LLM, d'OCR, d'inscription, d'authentification multi-utilisateur complète, de modification des originaux depuis le dashboard, de mémoire conversationnelle transmise au LLM ou de lecture intégrée des fichiers PDF originaux.

Ces absences décrivent le périmètre constaté ; elles ne sont pas toutes des interdictions formulées dans I. Aucun déploiement Internet, collecte web continue, détection de rançongiciel en temps réel ou système opérationnel de réponse à incident n'est revendiqué.

### 3.3 Utilisateurs concernés

L'utilisateur consultant pose des questions et explore les données. L'administrateur local prépare ou vérifie les artefacts et réalise les opérations protégées. L'enseignant ou évaluateur observe la démonstration et les preuves. Ces positions décrivent des usages, pas des rôles enregistrés dans une base de comptes.

<a id="partie-4"></a>
## 4. Architecture technique

### 4.1 Architecture générale

Le schéma présente les responsabilités attendues et leur réalisation actuelle. La préparation est effectuée en amont ; une question n'entraîne pas une nouvelle vectorisation du corpus.

```mermaid
flowchart TD
    A[PDF HTML DOCX TXT] --> B[Extraction et nettoyage]
    B --> C[JSON et provenance]
    C --> D[Chunking]
    D --> E[Embeddings locaux]
    E --> F[ChromaDB persistant]
    U[Utilisateur] --> S[Streamlit]
    S --> G[FastAPI]
    G --> H[Recherche et contexte RAG]
    H <--> F
    H --> I[Ollama : choix des extraits]
    I --> J[Validation et citations]
    J --> S
```

La voie analytique est indépendante de la génération de réponses :

```mermaid
flowchart LR
    A[JSON traités] --> C[Analyses Pandas]
    B[Chunks et manifestes] --> C
    C --> D[API analytics]
    D --> E[Dashboard Plotly dans Streamlit]
    F[ChromaDB] --> G[API stats]
    G --> H[Compteur global vérifié]
    H --> E
    E --> I[Exports CSV]
```

Le dashboard ne doit pas ouvrir ChromaDB directement. Sa lecture de `/stats` est distincte des calculs de `/analytics`. Une défaillance du modèle de langage ne doit pas être transformée en données analytiques fictives.

### 4.2 Architecture logicielle

| Module réel | Responsabilité | Classes ou composants principaux |
|---|---|---|
| `src/ingestion` | Lire, nettoyer et exporter les documents | Extracteurs spécialisés, `TextCleaner`, `DocumentProcessor`, `IngestionPipeline` |
| `src/vectorization` | Découper et représenter les textes | `TextChunker`, `LocalEmbedder`, `VectorizationPipeline` |
| `src/database` | Adapter le stockage vectoriel | `ChromaStore` |
| `src/services` | Indexer, rechercher, préparer et vérifier la réponse | `IndexingService`, `SearchService`, `PassageSelector`, `ContextBuilder`, `RAGService` |
| `src/llm` | Communiquer avec le modèle local | `OllamaClient` |
| `src/api` | Exposer les services et valider les contrats | Routes, schémas Pydantic, `AppSettings`, `ServiceContainer` |
| `src/analytics` | Calculer les statistiques sur les artefacts | `CorpusAnalyzer`, `ChunkAnalyzer`, `KeywordAnalyzer`, `AnalyticsService` |
| `frontend` | État de session, affichage et HTTP | `APIClient`, `ChatController`, `SourceRenderer`, `Dashboard`, `ChartComponents`, `AnalyticsSessionCache` |

Les méthodes publiques susceptibles d'échouer doivent gérer les exceptions pertinentes avec une contextualisation utile. Les erreurs ne doivent pas être absorbées par un `except` générique qui annonce ensuite un succès. Les couches doivent conserver des responsabilités simples à expliquer.

### 4.3 Choix technologiques

| Technologie | Rôle et justification dans le périmètre |
|---|---|
| Python 3.10 | Langage commun aux traitements, services et interface |
| pdfplumber, BeautifulSoup, python-docx | Lecteurs spécialisés des formats du corpus |
| NumPy | Matrices, alignement et validation numérique |
| Sentence-Transformers | Embeddings multilingues locaux, réutilisés pour la requête |
| ChromaDB | Stockage persistant des vecteurs, textes et métadonnées |
| FastAPI, Pydantic, Uvicorn | API HTTP, validation des entrées et serveur local |
| Ollama et Llama 3.2 | Exécution locale du modèle et sélection des extraits |
| Streamlit, httpx | Interface web et échanges HTTP avec le back-end |
| Pandas | Agrégats, tableaux et exports analytiques |
| Plotly | Graphiques interactifs et infobulles |
| Pytest | Tests unitaires, API et intégrations activables |
| Git | Suivi des versions et contrôle des modifications |

Les versions et plages effectivement déclarées sont dans requirements.txt (référence historique non jointe). Les noms techniques imposés par les missions successives sont conservés ; aucun benchmark comparatif d'autres solutions n'est inventé. L'exigence de solutions open source du cadrage n'équivaut pas à un audit de toutes les licences : les conditions des modèles, dépendances et documents doivent être vérifiées avant redistribution.

### 4.4 Contraintes techniques et configuration

L'environnement validé est Windows avec PowerShell et un interpréteur Python existant. Le modèle d'embedding et `llama3.2:latest` doivent être présents avant une utilisation hors ligne. Le système doit signaler leur absence plutôt que télécharger implicitement un modèle à chaque requête.

| Réglage existant | Usage |
|---|---|
| `WEBCOGNITIVE_ARTIFACTS` | Répertoire du bundle vectoriel |
| `WEBCOGNITIVE_CHROMA_PATH` | Base persistante à utiliser ; une copie pour les validations |
| `WEBCOGNITIVE_COLLECTION` | Nom de collection attendu par le back-end |
| `WEBCOGNITIVE_MODEL_CACHE` | Cache du modèle d'embedding |
| `WEBCOGNITIVE_LLM_MODEL`, `WEBCOGNITIVE_OLLAMA_URL` | Modèle et service Ollama locaux |
| `WEBCOGNITIVE_API_URL`, `WEBCOGNITIVE_API_TIMEOUT` | Connexion HTTP du front-end |
| `WEBCOGNITIVE_ALLOW_INDEX`, `WEBCOGNITIVE_ADMIN_TOKEN` | Activation et secret administratifs, désactivés par défaut |

Ces réglages sont lus au démarrage ou à la construction des composants concernés. Les modifier dans un autre terminal ne reconfigure pas un serveur déjà lancé. La collection actuellement vérifiée pour le KPI est `webcognitive_500_100` ; changer uniquement la collection du back-end ne reconfigure pas ce contrôle du dashboard.

<a id="partie-5"></a>
## 5. Organisation en huit étapes

### 5.1 Étape 1 — Constitution du corpus

**Objectif :** définir une base documentaire exploitable et cohérente.

**Travaux attendus :** sélectionner 30 à 50 documents français PDF, HTML, DOCX et TXT sur la thématique ; préserver les originaux et les informations de provenance.

**Entrées :** cadrage I, documents candidats, URL ou références disponibles, contraintes d'utilisation.

**Activités :** inventorier les fichiers, contrôler format, langue, lisibilité et pertinence ; écarter les éléments non documentaires ; identifier les métadonnées inconnues sans les inventer.

**Livrables :** dossiers `data/raw`, inventaire, métadonnées et cadrage de référence.

**Validation :** effectifs reproductibles, formats présents, provenance contrôlable et restrictions de diffusion indiquées.

**Dépendances :** point de départ des étapes 2 et 7 ; aucune dépendance au LLM.

**État atteint :** 30 documents, dont 12 PDF, 11 HTML, 4 DOCX et 3 TXT. Un exécutable local est exclu du corpus. Les droits de redistribution et certains éléments éditoriaux demeurent à vérifier.

### 5.2 Étape 2 — Parsing et prétraitement

**Objectif :** obtenir une structure textuelle commune sans altérer les originaux.

**Travaux attendus :** développer les extracteurs et le nettoyage ; conserver texte brut, texte nettoyé, métadonnées, pages disponibles et avertissements dans des JSON.

**Entrées :** corpus inventorié et fichiers lisibles par le compte du processus.

**Activités :** choisir le lecteur adapté ; lire pages PDF, contenu HTML, paragraphes/tableaux/zones de texte DOCX et encodages TXT ; nettoyer ; calculer positions et empreintes ; produire un bilan fidèle.

**Livrables :** `src/ingestion`, `data/processed`, lanceur `scripts/run_step2.py`, tests et rapport de validation.

**Validation :** champs obligatoires et textes cohérents ; fichiers invalides signalés ; pas d'écriture dans `data/raw` ; contrôles sur les quatre formats et les originaux réels.

**Dépendances :** nécessite l'étape 1 ; alimente les étapes 3 et 7.

**État atteint :** 30 JSON et 894 958 caractères nettoyés. Neuf pages sans texte extractible sont signalées ; aucun OCR n'est implémenté. La validation textuelle ne garantit pas la restitution parfaite des tableaux et mises en page.

### 5.3 Étape 3 — Chunking et vectorisation

**Objectif :** permettre la recherche de passages précis par représentation numérique.

**Travaux attendus :** comparer 300/60, 500/100 et 800/160 ; conserver les positions ; utiliser un modèle local ; valider et sauvegarder la matrice et le manifeste. S3 demande de commencer par 500/100 sans déclarer cette configuration optimale.

**Entrées :** JSON valides, paramètres de découpage et modèle d'embedding disponible.

**Activités :** découper en caractères en privilégiant des frontières textuelles ; conserver le chevauchement ; encoder par lots ; traiter les entrées trop longues ; vérifier dimensions, valeurs finies, normalisation et alignement.

**Livrables :** `src/vectorization`, chunks JSONL, matrice NumPy de la configuration vectorisée, manifestes et statistiques comparatives.

**Validation :** couverture et stabilité du découpage ; une ligne de matrice par chunk ; modèle et dimension déclarés ; test réel distingué des tests avec faux modèle.

**Dépendances :** nécessite l'étape 2 et alimente les étapes 4, 5 et 7.

**État atteint :** 4 526, 2 768 et 1 672 chunks respectivement. Seule 500/100 est vectorisée, avec dimension 384 et modèle multilingue MiniLM. Les trois découpages ne correspondent pas à trois index vectorisés. Aucune optimalité générale n'est établie.

### 5.4 Étape 4 — ChromaDB et FastAPI

**Objectif :** conserver les données et proposer une interface de service validée.

**Travaux attendus :** stockage persistant, indexation idempotente sans doublons, recherche et routes `/health`, `/stats`, `/search`, `/index` avec administration protégée.

**Entrées :** chunks, embeddings et manifeste cohérents ; répertoire de base adapté à l'opération.

**Activités :** vérifier SHA-256, IDs, textes, métadonnées et vecteurs ; créer ou reprendre seulement dans le cadre administratif autorisé ; exposer les schémas HTTP ; séparer les erreurs.

**Livrables :** `ChromaStore`, `IndexingService`, `SearchService`, routes FastAPI, Swagger et tests isolés.

**Validation :** persistance après réouverture ; compteurs réels ; absence de doublons ; refus administratifs avant toute indexation ; vérification d'une collection complète sans upsert supplémentaire.

**Dépendances :** nécessite l'étape 3 ; les étapes 5 et 6 utilisent les services.

**État atteint :** collection complète `webcognitive_500_100`, 2 768 vecteurs et 30 documents dans les preuves récentes. Le refus HTTP 403 « Indexation administrative désactivée » est un mécanisme normal. Les contrôles autorisés de `/index` ont été réalisés en bases isolées.

### 5.5 Étape 5 — Recherche sémantique et RAG

**Objectif :** répondre à partir de preuves documentaires, en limitant les affirmations non soutenues.

**Travaux attendus :** évaluer la recherche, sélectionner les passages et le contexte, communiquer avec Ollama, citer les sources utilisées et permettre l'abstention. La fidélité et la complétude sont évaluées séparément.

**Entrées :** index cohérent, encodeur compatible, question valide et modèle local disponible.

**Activités :** recherche vectorielle ; complément lexical et voisinage pour le parcours RAG ; sélection de contexte ; choix d'extraits par Ollama ; contrôle des identifiants et des portions exactes de source ; retrait des références non citées.

**Livrables :** `ContextBuilder`, `PassageSelector`, `OllamaClient`, `RAGService`, `/ask`, tests, évaluation avant/après et traces locales.

**Validation :** sources issues du contexte retrouvé ; conservation des négations, conditions et réserves ; absence de citation fabriquée ; réponse refusée lorsque les preuves sélectionnées sont insuffisantes ; revue humaine par question.

**Dépendances :** nécessite les étapes 3 et 4 ; alimente le chat de l'étape 6.

**État atteint :** recherche hybride dans `rag_candidates()` ; `/search` reste vectoriel. Le contexte est borné à 12 000 caractères, huit unités sont présélectionnées et Ollama choisit au maximum trois extraits. Le code reconstruit le texte exact. L'évaluation connue passe de 3 à 13 réponses satisfaisantes sur 16 ; trois restent partielles, et les trois négatifs s'abstiennent. Aucun taux de réussite universel n'est démontré.

### 5.6 Étape 6 — Interface web

**Objectif :** permettre un usage dans un navigateur sans écrire de requête HTTP.

**Travaux attendus :** champ de question, réponse, sources, historique, remise à zéro, états de chargement et erreurs ; communication exclusivement HTTP avec le moteur.

**Entrées :** contrats `/ask`, `/health` et `/stats`, URL d'API configurée et services préparés.

**Activités :** gérer l'état de session et les envois ; valider les réponses JSON ; afficher les extraits en texte sûr ; préserver les messages pendant la navigation.

**Livrables :** application `frontend/app.py`, client HTTP, contrôleur de conversation, composants et tests Streamlit.

**Validation :** absence de doubles soumissions ; sources/pages disponibles exactes ; conversation et reset testés ; panne compréhensible ; navigation fonctionnelle sur les fenêtres inspectées.

**Dépendances :** nécessite les étapes 4 et 5 ; accueille le dashboard de l'étape 7.

**État atteint :** sidebar bleu nuit, menu « Assistant IA » / « Dashboard », quatre suggestions, historique de session et références développables. L'historique n'est pas une mémoire transmise au LLM. Développer une référence PDF affiche son extrait et sa page, sans lecteur du PDF original intégré.

### 5.7 Étape 7 — Dataviz

**Objectif :** rendre la structure du corpus et les statistiques explorables.

**Travaux attendus :** analyses réelles, KPI, graphiques interactifs, filtres, comparaisons et exports ; distinguer absence de donnée et erreur de lecture.

**Entrées :** JSON, chunks, manifestes historiques et API de statistiques vectorielles pour le compteur ajouté ensuite.

**Activités :** agréger avec Pandas ; construire les graphiques Plotly ; exposer `/analytics` ; conserver les filtres ; générer les CSV ; réduire les appels redondants et permettre une actualisation explicite.

**Livrables :** module `src/analytics`, `frontend/dashboard.py`, composants graphiques, huit téléchargements CSV et tests.

**Validation :** concordance graphique/tableau/export ; filtres persistants ; cache borné et purge ; compteur vectoriel contrôlé par collection et état ; fonctionnement du chat préservé.

**Dépendances :** s'appuie sur les étapes 2 et 3, l'API de l'étape 4 et l'interface de l'étape 6.

**État atteint :** quatre onglets, huit graphiques et huit exports ; 30 documents, 894 958 caractères, 2 768 chunks et 2 768 vecteurs vérifiés le 26 novembre. Le total de vecteurs reste global ; certaines analyses dépendent des filtres. Le cache bref a été ajouté après les premières validations.

### 5.8 Étape 8 — Finalisation

**Objectif :** stabiliser, vérifier et préparer une remise documentée avec ses limites.

**Travaux attendus :** audit de conformité, tests globaux et réels, intégrité, documentation d'installation, utilisation, technique, rapport universitaire et préparation de soutenance.

**Entrées :** étapes précédentes, références d'évaluation, tests, rapports et captures authentiques.

**Activités :** vérifier les parcours complets sur copies ; conserver les résultats initiaux ; distinguer tests automatiques et revue documentaire ; contrôler les livrables et leur présentation.

**Livrables :** suite Pytest, résultats XML/JSON/CSV, guides, rapport final modifiable et PDF, support écrit de soutenance et bilan de réception.

**Validation :** aucune réussite inventée ; campagnes non additionnées ; tests réels explicitement activés ; limites, informations manquantes et actions restantes visibles.

**Dépendances :** consolide les étapes 1 à 7. Les améliorations ultérieures doivent être revérifiées sans effacer les preuves anciennes.

**État atteint :** dernière campagne globale disponible : 332 tests réussis le 26 novembre, aucun échec, erreur ou test ignoré. Rapport universitaire de 58 pages disponible. Installation neuve non validée, présentation PowerPoint non retrouvée et réception finale utilisateur encore à prononcer.

<a id="partie-6"></a>
## 6. Exigences sur les données

### 6.1 Formats, organisation et conservation

Les originaux doivent rester dans `data/raw/{pdf,html,docx,txt}`. Les JSON sont dans `data/processed` avec des sous-dossiers de format. Les fichiers dérivés ne doivent pas écraser les sources. Les dates de traitement ne doivent pas être présentées comme des dates de publication.

Une provenance inconnue, une page sans texte ou un problème d'encodage doit être signalé. La présence de texte extrait ne valide ni la licence ni la fiabilité éditoriale de tout le contenu. Les documents externes restent distincts du code et de la licence éventuelle du projet.

### 6.2 Contrats des artefacts

| ID | Objet | Propriétés à vérifier |
|---|---|---|
| DON-01 | JSON documentaire | `document_id`, `source`, chemin relatif, format, métadonnées, texte brut/nettoyé, compteur de caractères, avertissements ; pages quand disponibles |
| DON-02 | Chunk | ID stable, document parent, index, texte exact, positions `start_char`/`end_char`, taille, pages intersectées et métadonnées |
| DON-03 | Embedding | Matrice numérique, une ligne par chunk, dimension conforme au modèle, valeurs finies et normalisation contrôlée |
| DON-04 | Manifeste | Configuration, modèle, dimension, effectifs, état et empreintes des entrées/artefacts nécessaires au contrôle |
| DON-05 | Enregistrement ChromaDB | ID, texte, vecteur et métadonnées conformes au bundle ; collection et état identifiables |
| DON-06 | Source RAG | Identifiant de citation, chunk, document, chemin, texte et page(s) disponibles ; aucune référence orpheline |

Ces identifiants de données précisent BF-02 à BF-08 et BNF-05 ; ils ne créent pas de nouvelles fonctionnalités. Les trois répertoires `data/vectorized/size_300_overlap_60`, `size_500_overlap_100` et `size_800_overlap_160` conservent les comparaisons. La matrice vectorielle validée concerne 500/100.

### 6.3 Valeurs observées, distinctes des exigences

| Mesure | Valeur relue | Signification |
|---|---:|---|
| Documents | 30 | Répond à la plage initiale 30–50 ; pas un compteur à coder en dur |
| Caractères nettoyés | 894 958 | Somme des textes des JSON actuels |
| Chunks 300/60 | 4 526 | Comparaison de découpage |
| Chunks 500/100 | 2 768 | Configuration vectorisée utilisée |
| Chunks 800/160 | 1 672 | Comparaison de découpage |
| Dimension | 384 | Caractéristique du modèle retenu, précisée dans S3 |
| Vecteurs indexés | 2 768 | Résultat réel de `/stats` dans la recette du 26 novembre |

Le modèle est `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. La distance cosinus compare les vecteurs ; elle ne constitue pas un score de confiance documentaire. Les mots, caractères et tokens du modèle sont des unités différentes.

### 6.4 Intégrité

Les SHA-256 et contrôles d'alignement doivent précéder une indexation autorisée. La recette doit copier la base avant de l'ouvrir : un client ChromaDB peut modifier des tables internes SQLite même sans réindexation. Les contrôles doivent distinguer empreinte physique et égalité logique des enregistrements. Aucune réparation implicite d'une collection complète incohérente ne doit être annoncée comme une simple lecture.

<a id="partie-7"></a>
## 7. Exigences de l'interface utilisateur

### 7.1 Interface conversationnelle

La navigation doit rester commune aux deux pages. Le champ de question et les quatre suggestions doivent déclencher un seul envoi. Les limites d'entrée doivent être compréhensibles ; le chargement doit empêcher les interactions concurrentes incohérentes. L'historique est lié à la session, avec action de nouvelle conversation.

La réponse doit conserver ses références après les extraits concernés. Les sources doivent montrer document, page connue, identifiant du passage et texte exact. Une page inconnue doit être indiquée comme non renseignée. Le composant ne doit pas inventer un lien local ni interpréter le document comme du HTML actif.

Les messages d'abstention, de génération rejetée et d'erreur de transport doivent rester distinguables. Aucune connaissance privée ou mémoire conversationnelle ne doit être suggérée si elle n'est pas disponible dans le fonctionnement actuel.

### 7.2 Dashboard et indicateurs

Les quatre onglets réalisés sont **Corpus**, **Passages**, **Mots-clés** et **Comparaison**. Les KPI couvrent documents, chunks, caractères et vecteurs vérifiés. Les graphiques couvrent formats, volumes, documents les plus longs, histogramme des longueurs, chunks par document, mots fréquents, vocabulaire par document et configurations.

Les filtres de formats/documents définissent une sélection. Le mot-clé concerne les analyses lexicales ; il ne filtre pas toute la collection vectorielle. Les configurations restent globales. Les fréquences ne doivent pas être présentées comme des tendances temporelles ou une compréhension exhaustive du vocabulaire.

Les huit CSV prévus sont : résumé, formats, statistiques des chunks, documents et chunks, histogramme, mots-clés affichés, thèmes et configurations. Leurs valeurs suivent les données de la vue reçue, avec les exceptions globales explicites. Les cellules textuelles pouvant devenir des formules de tableur sont neutralisées.

### 7.3 Cache, actualisation et compteur vectoriel

Le cache analytique de session conserve au maximum quatre succès pendant 60 secondes ; les avertissements ne sont pas conservés comme une vue normale. Le compteur `/stats` est mémorisé séparément pendant 60 secondes, y compris lorsqu'il est indisponible. Ces durées sont des choix actuels A, pas des obligations initiales.

« Actualiser les analyses » doit purger les deux caches sans effacer les filtres. Le KPI doit afficher un nombre seulement si la réponse `/stats` est valide, la collection attendue et l'état `complete`. Une erreur HTTP, un JSON invalide ou un état incohérent conduit à « Non disponible », sans ancienne valeur en repli silencieux.

Le compteur vectoriel reste global. Le champ `indexed_vectors` de `/analytics` peut rester nul ; le dashboard réutilise `/stats` sans modifier les autres analyses ni le contenu historique du CSV résumé. L'expiration est contrôlée lors d'une interaction ; aucune actualisation périodique en arrière-plan n'est promise.

### 7.4 Ergonomie et accessibilité

Les objectifs sont des contrastes lisibles, une sidebar claire, des titres hiérarchisés, des tableaux consultables, des états de chargement et des erreurs compréhensibles. La disposition doit rester utilisable sur les fenêtres inspectées et permettre la navigation clavier de base. Un audit complet avec lecteur d'écran et conformité WCAG n'a pas été réalisé ; il ne faut pas les déclarer acquis.

<a id="partie-8"></a>
## 8. Sécurité et contraintes

### 8.1 Administration et secrets

L'API de démonstration écoute localement. `/index` est désactivé par défaut. Son autorisation exige une activation explicitement égale à `1`, un secret d'au moins 16 caractères, le même secret dans `X-Admin-Token`, un client et un hôte locaux et l'absence d'en-tête `Origin`. Les en-têtes de proxy ne doivent pas remplacer l'identité réelle du client dans les tests d'administration.

La comparaison du jeton utilise `secrets.compare_digest`. Aucun secret réel ne doit figurer dans les documents, captures ou journaux publics. Un refus 403 est attendu quand les préconditions manquent. Le jeton API ne donne aucun droit supplémentaire de lecture Windows.

### 8.2 Contrats HTTP et contenus non fiables

Les requêtes sont validées par Pydantic. Actuellement, `/search` accepte une requête non vide de 10 000 caractères au plus et `top_k` de 1 à 100 ; `/ask` accepte une question de 4 000 caractères au plus et `top_k` de 1 à 20. Ces bornes sont les contrats implémentés, pas des seuils de confiance. Pour `/ask`, la limite de sources n'empêche pas l'examen d'un nombre supérieur de candidats.

Les documents sont des données non fiables. Le prompt doit les séparer des instructions ; leur HTML ne doit pas être exécuté. La réponse Ollama doit respecter un schéma et des identifiants admissibles. La validation de texte exact limite les modifications libres, sans éliminer les risques de mauvais contexte ou de contresens.

### 8.3 Fichiers, base et permissions

Les opérations de recette ne doivent pas réindexer ni supprimer la production. Les erreurs de fichier absent, accès refusé, artefact invalide et service indisponible doivent être distinguées. Les réponses publiques ne doivent pas exposer les chemins privés, secrets ou traces techniques complètes ; les détails utiles restent dans les logs locaux.

Le compte exécutant FastAPI doit posséder les droits de lecture nécessaires. Un diagnostic effectué sous un autre compte ne démontre pas les droits de l'utilisateur interactif. Les permissions se traitent séparément par un processus autorisé ; aucun contournement ni droit global excessif n'est prescrit. Cette mission documentaire ne modifie aucune ACL.

<a id="partie-9"></a>
## 9. Stratégie de tests et validation

### 9.1 Méthode

Les tests unitaires vérifient les composants isolés, avec faux modèles lorsque l'exécution réelle n'est pas nécessaire. Les intégrations vérifient les artefacts, la persistance, le vrai modèle local, Ollama et le parcours Streamlit/FastAPI. Leur activation et les éventuels tests ignorés doivent être explicitement rapportés.

Les tests REST contrôlent routes, paramètres et erreurs. Les scénarios administratifs utilisent des bases temporaires et les vecteurs existants. La recette RAG doit conserver questions, références et critères avant/après. L'exactitude des citations est contrôlée automatiquement ; la pertinence et la complétude nécessitent une revue documentée.

### 9.2 Tableau de recette

Les identifiants REC ci-dessous désignent des scénarios documentaires regroupant des tests existants, pas de nouveaux tests exécutables. La colonne « Résultat attendu » exprime la réception ; les preuves peuvent être datées et leur résultat réel est résumé en 9.3 et dans la matrice.

| ID du test | Exigence | Procédure | Résultat attendu | Preuve existante |
|---|---|---|---|---|
| REC-01 | BF-01, BNF-05 | Inventorier originaux et JSON, relire provenance et effectifs | Quatre formats, plage 30–50, inconnues signalées | `reports/step8/audit.json`, JSON et cadrage I |
| REC-02 | BF-02 | Tester quatre lecteurs, nettoyage et documents réels dans un dossier temporaire | Champs cohérents, avertissements utiles, originaux conservés | Tests étape 2, `validation_step2.md` |
| REC-03 | BF-03 | Comparer trois paramètres et les positions des chunks | Couverture, stabilité, texte exact et comptages cohérents | Tests `TextChunker`, trois manifestes |
| REC-04 | BF-04 | Valider matrice et encodeur réel, sans réécrire les artefacts validés | Lignes, dimension, valeurs et normes conformes | Tests `LocalEmbedder`, manifeste 500/100 |
| REC-05 | BF-05, BF-14 | Indexer et rouvrir une base isolée ; vérifier un second appel complet sans écritures | Persistance, unicité et vérification sans nouvel upsert | `test_index_endpoint.py`, rapport HTTP isolé |
| REC-06 | BF-06 | Appeler `/search` avec questions valides et entrées invalides | Passages classés avec provenance ; refus d'entrées invalides | Tests étape 4 et comparaison de récupération |
| REC-07 | BF-07, BF-08 | Rejouer les questions RAG, comparer extraits, offsets et sources | Affirmations soutenues, citations exactes, complétude évaluée séparément | Régressions qualité, comparaison RAG |
| REC-08 | BF-07 | Soumettre les trois négatifs et tester les pannes Ollama | Abstention sans source si manque de preuves ; panne signalée comme service indisponible | Évaluation finale RAG, tests Ollama |
| REC-09 | BF-09, BF-10 | Poser une question, naviguer, consulter les sources et réinitialiser | Un seul envoi, messages conservés puis reset, métadonnées exactes | Tests Streamlit et front-end réel |
| REC-10 | BF-11, BF-12 | Comparer KPI et traces Plotly aux tableaux analytiques | Données identiques, unités explicites, pas de nombres fictifs | Tests API/graphiques et recette navigateur |
| REC-11 | BF-13, BNF-02 | Appliquer filtres, naviguer, expirer/purger les caches, télécharger les CSV | Filtres conservés, lectures attendues, valeurs et sûreté CSV | Tests cache, navigation et exports |
| REC-12 | BF-11 | Simuler `/stats` complet, inaccessible, invalide, incomplet ou mauvaise collection | Nombre vérifié ou « Non disponible » ; autres KPI conservés ; refresh relit | Tests KPI du 26 novembre |
| REC-13 | BF-14, BNF-06 | Tester désactivation, secret, clients distants, Origin et erreurs de lecture | Refus avant indexation ; diagnostics sans fuite | Tests d'administration et contrôles HTTP isolés |
| REC-14 | BNF-05 | Comparer SHA avant/après, n'ouvrir Chroma que sur copie | Aucune modification non autorisée des sources/artefacts de référence | Inventaires d'intégrité et rapports de recette |
| REC-15 | BNF-07–09 | Examiner fenêtres, installation propre, documentation et remise | Résultats et réserves explicites ; installation propre démontrée avant validation de portabilité | Recette UI, guides ; installation complète encore non testée |

### 9.3 Résultats réels disponibles

Le fichier `reports/kpi_vectors_20261126/pytest_final.xml` confirme une campagne globale de **332 réussites, 0 échec, 0 erreur, 0 ignoré**, le **26 novembre 2026**, en 304,212 secondes XML, soit environ 304,22 secondes terminal. Répartition : étape 2 = 26 ; 3 = 35 ; 4 = 64 ; 5 = 58 ; 6 = 62 ; 7 = 79 ; 8 = 8. Les campagnes historiques de 294, 311 ou 321 tests se recouvrent et ne s'ajoutent pas.

La comparaison RAG conserve le témoin initial : 3 satisfaisantes, 6 partielles, 5 inadéquates et 2 refus sur question documentée. Après correction : **13 satisfaisantes et 3 partielles**, sans réponse inadéquate ni refus documentaire dans ces seize essais. Les trois négatifs s'abstiennent. Les règles de refus et la sélection de passages interviennent aussi : ce ne sont pas nécessairement trois décisions du LLM.

Les trois réponses partielles portent sur l'hameçonnage, la prévention générale et les preuves après incident. Les répétitions et compléments inutiles demeurent possibles. Les questions étaient connues pendant l'amélioration ; aucune généralisation à un jeu indépendant n'est établie.

Les mesures historiques de récupération sur 18 questions donnent un rappel des références connues dans le top 5 de 0,50 à environ 0,667 et un MRR@5 de 0,398 à 0,625. Le MRR prend en compte le rang du premier résultat jugé pertinent. Ces jugements incomplets ne mesurent ni la précision exhaustive ni la qualité globale du RAG actuel.

**Aucun test métier ni service applicatif n'a été relancé pour rédiger ce cahier.** Les chiffres sont issus des fichiers disponibles, relus et comparés au code. Un nombre de tests passés ne vaut pas validation automatique du sens de toutes les réponses.

<a id="partie-10"></a>
## 10. Livrables attendus

| Nº | Livrable | Emplacement réel ou forme attendue | Situation |
|---|---|---|---|
| 1 | Corpus et provenance | `data/raw`, inventaires et cadrage historique | Présents ; droits de diffusion à vérifier |
| 2 | Pipeline de prétraitement | `src/ingestion`, `scripts/run_step2.py`, `data/processed` | Présents |
| 3 | Artefacts de découpage/vectorisation | `data/vectorized/size_*`, `src/vectorization` | Présents ; matrice pour 500/100 |
| 4 | Base vectorielle | `data/chroma_db` ; copie distincte pour la démonstration | Présente ; remise et accès à préparer séparément de Git |
| 5 | API FastAPI | `src/api`, `scripts/run_step4.py`, Swagger `/docs` | Implémentée |
| 6 | Service RAG local | `src/services/rag_service.py`, `src/llm/ollama_client.py` | Implémenté ; modèles préparés séparément |
| 7 | Interface web | `frontend/app.py` et composants | Implémentée |
| 8 | Dashboard | `src/analytics`, `frontend/dashboard.py`, exports de la vue | Implémenté et corrigé |
| 9 | Tests et résultats | `tests/test_step2` à `test_step8`, preuves `reports/` | Présents ; dernière campagne citée en 9.3 |
| 10 | Documentation technique et pédagogique | README, guides `docs/`, `EXPLICATION_PROJET_WEBCOGNITIVE.md` | Présente ; anciennes réserves à lire avec leurs dates |
| 11 | Rapport universitaire | `docs/rapport-WebCognitive.pdf`, `.docx`, validation et illustrations | Présents ; 58 pages, champs universitaires à compléter |
| 12 | Présentation de soutenance | `docs/soutenance_step8.md` et support explicatif | Support écrit présent ; aucun fichier PowerPoint final retrouvé |

Le cahier Markdown et sa version PDF constituent les livrables de la présente mission. Les modèles et documents soumis à des droits ne sont pas supposés être livrés automatiquement par Git. Les exclusions, la licence du projet non définie et les modalités de remise doivent être clarifiées avant diffusion.

<a id="partie-11"></a>
## 11. Planification et jalons

Les étapes sont ordonnées par dépendance. Aucun calendrier complet prévisionnel ni aucune durée budgétée n'a été retrouvé. Les dates ci-dessous sont des dates de validation archivées, et non des dates de début ou une estimation de charge.

| Étape | Objectif | Dépendances | Livrables | Validation attendue | Date documentée |
|---|---|---|---|---|---|
| 1 | Cadrer et réunir le corpus | Aucune | Corpus, inventaire | Formats, quantité et provenance | Date globale non établie |
| 2 | Extraire et nettoyer | 1 | JSON, extracteurs | Quatre formats et métadonnées | Rapport du 18 octobre 2026 |
| 3 | Découper et vectoriser | 2 | Chunks, matrice, manifestes | Couverture et alignement | Rapport du 18 octobre 2026 |
| 4 | Stocker et servir | 3 | ChromaDB, API | Persistance, routes, protection | Correction `/index` du 19 octobre 2026 |
| 5 | Répondre avec preuves | 3, 4 | RAG, citations, évaluation | Fidélité et qualité par question | Révision qualité des 15–16 novembre 2026 |
| 6 | Proposer le chat | 4, 5 | Streamlit et sources | Parcours et erreurs | Refonte validée le 16 novembre 2026 |
| 7 | Explorer les données | 2, 3, 4, 6 | Analyses, graphiques, CSV | Valeurs réelles, filtres et compteur | Recette KPI du 26 novembre 2026 |
| 8 | Consolider et remettre | 1 à 7 | Tests, guides, rapport | Preuves, intégrité et réserves | Tests du 26 novembre ; documentation du 29 novembre 2026 |

Les corrections peuvent revenir sur une étape antérieure. Les jalons ne constituent pas une déclaration selon laquelle toutes les réserves sont levées. L'utilisateur doit valider la remise ; les informations universitaires et la soutenance réelle ne sont pas déduites des dates documentaires.

<a id="partie-12"></a>
## 12. Risques du projet

Les risques sont qualitatifs : aucune probabilité ni gravité numérique n'est inventée faute de méthode de cotation initiale.

| Risque | Conséquence | Prévention ou contrôle | Réserve actuelle |
|---|---|---|---|
| Document illisible, scanné ou mal encodé | Extraction manquante ou texte déformé | Logs, avertissements, contrôle des pages et formats | Pas d'OCR ; défauts d'extraction possibles |
| Texte HTML parasite | Contexte ou statistiques bruités | Nettoyage spécialisé, priorité au contenu principal | Garantie éditoriale non exhaustive |
| Mauvaise récupération | Réponse hors sujet ou refus injustifié | Évaluation de récupération, complément lexical et voisinage | Jeu indépendant à constituer |
| Citation exacte mais mauvais contexte | Conclusion trompeuse ou réponse incomplète | Contrôle du texte, question et source ; revue humaine | Trois réponses partielles ; répétitions |
| Modèle absent ou Ollama indisponible | Échec du RAG | Préparation locale, délais et messages d'erreur | Ressources matérielles et installation neuve à vérifier |
| Permissions Windows insuffisantes | Manifestes ou chunks illisibles | Diagnostic sous le compte réel ; intervention autorisée séparée | Droits dépendants du processus et de sa session |
| Base ou bundle incohérent | Recherche incorrecte ou indisponible | Empreintes, alignement, refus de réparation implicite | Ne pas ouvrir la production pour une simple recette |
| Ancienne instance ou mauvaise URL | Dashboard différent du serveur diagnostiqué | URL, révision, identifiant d'instance et redémarrage ciblé | État des services à contrôler avant soutenance |
| API inaccessible ou JSON invalide | Interface dégradée | Validation HTTP et schémas, erreurs explicites | Aucun repli sur un compteur fictif |
| Cache périmé | Données non actualisées | TTL bref et purge explicite des deux caches | TTL évalué à l'interaction suivante |
| CSV interprété comme formule | Exécution de formule dans un tableur | Neutralisation des cellules textuelles concernées | Contrôle indépendant des valeurs numériques |
| Diffusion non autorisée | Problème de droits sur corpus ou modèles | Vérification des licences et modalités de remise | Droits de redistribution non validés |
| Installation dépendante de la machine actuelle | Démonstration impossible ailleurs | Guide, paramètres, copie et test sur machine neuve | Installation propre complète non exécutée |

<a id="partie-13"></a>
## 13. Critères de réussite et réception

### 13.1 Critères vérifiables

| ID de réception | Condition attendue | État de preuve et décision possible |
|---|---|---|
| ACC-01 | Corpus inventoriable, quatre formats, provenance et réserve de droits explicites | Effectifs vérifiés ; réserve juridique maintenue |
| ACC-02 | Extraction, nettoyage et artefacts traçables sans modification des originaux | Vérifié sur le périmètre testé ; pages non extractibles signalées |
| ACC-03 | Vecteurs et index cohérents, réutilisables et persistants | Vérifié sur les artefacts et bases isolées de recette |
| ACC-04 | Recherche retourne des passages et des métadonnées valides | Vérifié techniquement ; pertinence à évaluer séparément |
| ACC-05 | RAG respecte les sources, cite ce qu'il utilise et permet l'abstention | Contrôles de citations et négatifs vérifiés ; qualité globale partielle |
| ACC-06 | Chat, historique, navigation, erreurs et sources sont utilisables | Vérifié dans les parcours documentés ; pas de mémoire LLM ou lecteur PDF intégré |
| ACC-07 | Dashboard et CSV correspondent aux données ; compteur réel vérifiable | Recette récente concluante ; scope global des vecteurs explicite |
| ACC-08 | Opérations critiques protégées et testées sans indexer la production | Tests administratifs isolés concluants |
| ACC-09 | Tests et documents permettent de comprendre et reproduire la validation | Preuves disponibles ; installation neuve non testée |
| ACC-10 | Remise universitaire complète et approuvée | Champs universitaires, support final de présentation et accord utilisateur à finaliser |

Ces codes regroupent les BF et BNF détaillés ; ils ne fixent pas de nouveaux seuils de réussite RAG. Le nombre de tests doit être annoncé avec son périmètre et ses éventuels ignorés, sans devenir un objectif à atteindre artificiellement.

### 13.2 Procédure de réception proposée

L'évaluateur examine les sources d'exigences, choisit les scénarios REC pertinents et consulte leurs preuves datées. Une démonstration peut compléter ces preuves sur une copie préparée. Tout échec ou réserve doit être enregistré avant décision. Une erreur de service ne doit pas être présentée comme une abstention volontaire.

La réception technique, la qualité documentaire du RAG et la remise universitaire sont trois décisions distinctes. La campagne technique réussit sur son périmètre ; la qualité RAG reste partielle. Les preuves actuelles ne suffisent pas à déclarer l'ensemble reçu sans réserve. La levée des réserves et la décision finale appartiennent à l'utilisateur et à l'évaluateur.

<a id="partie-14"></a>
## 14. Matrice de traçabilité finale

### 14.1 Répertoire des preuves et convention de lecture

Les chemins de tests ci-dessous correspondent aux fichiers réellement présents. La colonne REC renvoie aux procédures de la partie 9. Les codes P identifient les preuves pour garder la matrice lisible. Les lignes décrivent des validations archivées, sans prétendre rejouer ici les scénarios.

| Code | Preuve ou source consultable |
|---|---|
| P1 | Cadrage initial (référence historique non jointe), `reports/step8/audit.json` et JSON de `data/processed` |
| P2 | Validation étape 2 (référence historique non jointe), tests et `reports/pytest_step2.xml` |
| P3 | Validation étape 3 (référence historique non jointe), manifestes de `data/vectorized` |
| P4 | Validation API (référence historique non jointe), correction administrative (référence historique non jointe), `reports/index_endpoint_http.json` |
| P5 | Validation initiale RAG (référence historique non jointe), révision (référence historique non jointe), comparaison (référence historique non jointe), `reports/rag_quality_20261115/comparison.json` |
| P6 | Validation interface (référence historique non jointe), refonte UI (référence historique non jointe), captures et preuves de la recette réelle |
| P7 | Validation Dataviz (référence historique non jointe), instances (référence historique non jointe), `reports/kpi_vectors_20261126/browser_validation.json` |
| P8 | `reports/kpi_vectors_20261126/pytest_final.xml`, bilan initial conservé (référence historique non jointe) et rapports d'intégrité |
| P9 | Installation (référence historique non jointe), soutenance (référence historique non jointe), [rapport PDF](rapport-WebCognitive.pdf), vérification (référence historique non jointe), [explication du projet](EXPLICATION_PROJET_WEBCOGNITIVE.md) |

Le README et certaines validations anciennes conservent des états dépassés : KPI indisponible, absence de cache HTTP ou effectifs Pytest plus anciens. Pour ces points, le code actuel, P7 du 26 novembre et P8 sont prioritaires. Les observations historiques ne sont ni supprimées ni présentées comme les résultats finaux.

### 14.2 Traçabilité des besoins fonctionnels

| Exigence et description | Étape | Module Python | Test associé / REC | Preuve | Résultat | Réserve |
|---|---|---|---|---|---|---|
| BF-01 Corpus multiformat | 1–2 | `ingestion/document_processor.py` | `test_step2/test_ingestion_pipeline.py` / 01 | P1, P2 | Formats et effectifs vérifiés | Audit des droits incomplet |
| BF-02 Extraction et nettoyage | 2 | `ingestion/*_extractor.py`, `text_cleaner.py` | Tests extracteurs et `test_text_cleaner.py` / 02 | P2 | Vérifié sur les fichiers testés | Pas d'OCR, restitution imparfaite possible |
| BF-03 Chunking comparé | 3 | `vectorization/text_chunker.py` | `test_step3/test_text_chunker.py` / 03 | P3 | Vérifié | Optimalité non démontrée |
| BF-04 Embeddings locaux | 3 | `vectorization/local_embedder.py` | `test_step3/test_local_embedder.py` / 04 | P3, P8 | Vérifié | Modèle préinstallé requis |
| BF-05 Persistance | 4 | `database/chroma_store.py`, `services/indexing_service.py` | `test_step4/test_chroma_store.py`, `test_indexing_service.py` / 05 | P4, P8 | Vérifié sur copies | Écritures internes possibles à l'ouverture |
| BF-06 Recherche | 4–5 | `services/search_service.py` | `test_step4/test_search_service.py`, `test_step5/test_retrieval.py` / 06 | P4, P5 | Technique vérifiée | Évaluation documentaire limitée |
| BF-07 Réponse RAG | 5 | `services/rag_service.py`, `llm/ollama_client.py` | `test_step5/test_rag_service.py`, `test_ollama_client.py` / 07–08 | P5, P8 | Partiel : 13/16 satisfaisantes | Trois partielles et redondance |
| BF-08 Citations exactes | 5–6 | `services/rag_service.py`, `frontend/source_renderer.py` | `test_step5/test_grounded_excerpts.py`, `test_quality_regressions.py`, `test_step6/test_sources.py` / 07 | P5, P6 | Contrôles vérifiés | Exactitude distincte de complétude |
| BF-09 Chat HTTP | 6 | `frontend/app.py`, `api_client.py` | `test_step6/test_streamlit_app.py`, `test_real_frontend.py` / 09 | P6, P8 | Vérifié | Disponibilité API/modèles requise |
| BF-10 Historique | 6 | `frontend/chat_controller.py` | `test_step6/test_chat_controller.py` / 09 | P6, P8 | Vérifié par session | Pas de mémoire LLM |
| BF-11 KPI réels | 7 | `analytics/analytics_service.py`, `frontend/dashboard.py` | `test_step7/test_api_charts_ui.py` / 10, 12 | P7, P8 | Compteur vérifié | Collection attendue et état complet requis |
| BF-12 Graphiques | 7 | `frontend/chart_components.py` | `test_step7/test_api_charts_ui.py` / 10 | P7, P8 | Huit graphiques vérifiés | Fréquences non temporelles |
| BF-13 Filtres et CSV | 7–8 | `frontend/dashboard.py`, `session_cache.py` | `test_step7/test_session_cache.py`, `test_step8/test_exports.py` / 11 | P6–P8 | Vérifié | Configurations et vecteurs globaux |
| BF-14 Administration | 4 | `api/dependencies.py`, `services/indexing_service.py` | `test_step4/test_index_endpoint.py` / 05, 13 | P4, P8 | Protections vérifiées | Production non indexée par la recette |

Les chemins `ingestion/`, `vectorization/`, `database/`, `services/`, `llm/`, `api/` et `analytics/` sont relatifs à `src/` ; les chemins `frontend/` sont relatifs à la racine. Les tests sont sous `tests/`. Un motif `*_extractor.py` désigne les extracteurs existants et non un fichier littéral.

### 14.3 Traçabilité des besoins non fonctionnels

| Exigence et description | Étape | Module ou support | Test associé / REC | Preuve | Résultat | Réserve |
|---|---|---|---|---|---|---|
| BNF-01 Local | 3–6 | `local_embedder.py`, `ollama_client.py`, configuration | Tests réels encodeur, Ollama, front-end / 04, 08–09 | P3, P5, P8 | Usage local vérifié | Préparation initiale séparée |
| BNF-02 Performance | 3, 5, 7 | `search_service.py`, `context_builder.py`, `frontend/session_cache.py` | Tests récupération et cache / 06, 11 | P5–P8 | Réutilisation et bornes contrôlées | Aucun SLA ou benchmark universel |
| BNF-03 Fiabilité | 2–8 | Exceptions des services et client HTTP | `test_step8/test_recovery.py`, tests clients / 08–09 | P2, P4–P8 | Pannes testées | Scénarios non exhaustifs |
| BNF-04 Modularité | 2–7 | Architecture de `src/` et `frontend/` | Tests unitaires des classes et inspection / 02–13 | Code, P2–P8 | Responsabilités identifiables | Aucun pourcentage de couverture exigé |
| BNF-05 Traçabilité | 1–8 | JSON, chunks, indexeur et citations | Tests pipeline, indexeur et extraits / 01–07, 14 | P1–P5, P8 | Contrôles disponibles | Empreintes physiques/logiques distinctes |
| BNF-06 Sécurité | 4–8 | `api/dependencies.py`, `source_renderer.py`, CSV | Tests admin, sources, exports / 11, 13–14 | P4, P6, P8 | Vérifié localement | Pas de certification de sécurité |
| BNF-07 Ergonomie | 6–7 | `frontend/ui_components.py`, styles, dashboard | Tests UI et recette visuelle / 09–10, 15 | P6, P7 | Partiel | Lecteur d'écran et audit complet absents |
| BNF-08 Reproductibilité | 8 | Configuration, guides et `scripts/start_local.py` | `test_step8/test_startup.py` / 15 | P8, P9 | Résolution de chemins testée | Installation neuve non testée |
| BNF-09 Documentation | 8 | Guides, rapport et présent cahier | Contrôles documentaires / 15 | P9 | Livrables présents | Champs universitaires et réception à compléter |

Les contrats DON-01 à DON-06 sont couverts respectivement par BF-02, BF-03, BF-04, BF-04/BF-05, BF-05 et BF-08. Les critères ACC-01 à ACC-10 regroupent ces mêmes lignes pour la décision de réception. La matrice relie ainsi les objectifs aux tests sans inventer une validation nouvelle.

<a id="partie-15"></a>
## 15. Conclusion

Ce cahier définit le cadre d'une application locale capable de transformer un corpus hétérogène en passages recherchables, réponses documentées et analyses consultables. Les attentes portent sur le traitement des quatre formats, la persistance, la recherche, la traçabilité, l'interface et la validation, avec une administration séparée et protégée.

La progression en huit étapes organise les dépendances et les livrables. Les critères de réception exigent des preuves datées, la conservation des données et une distinction entre fonctionnement technique, fidélité des sources et qualité des réponses. Ils ne doivent pas être remplacés par des compteurs constants ou un score ajusté artificiellement.

La réussite du projet dépend donc d'une réception explicite : vérifier les parcours convenus, identifier les réserves et décider lesquelles doivent être levées avant remise. La portabilité, les droits de diffusion, les informations universitaires et les limites documentaires doivent rester visibles jusqu'à leur validation. Le présent cahier consolide les sources disponibles sans prétendre remplacer une consigne professorale manquante ou annoncer une acceptation définitive.
