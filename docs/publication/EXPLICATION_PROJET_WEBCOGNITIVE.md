> Copie pour consultation GitHub : chemins personnels neutralisés ; liens historiques indisponibles signalés. L'original local est conservé.

# Comprendre et présenter WebCognitive Engine

Documentation pédagogique préparée le **29 novembre 2026** à partir du dépôt réel. Elle décrit la version actuelle du code et distingue les résultats archivés des vérifications effectuées pour ce document. Elle sert de support de compréhension et de soutenance ; elle ne remplace pas les rapports détaillés.

**L'idée à retenir :** WebCognitive Engine transforme des documents de cybersécurité de plusieurs formats en une base consultable par une recherche intelligente, un assistant local avec sources et un dashboard analytique.

## Sommaire

1. [Présentation générale](#partie-1)
2. [Architecture générale](#partie-2)
3. [Les huit étapes du projet](#partie-3)
4. [Technologies utilisées](#partie-4)
5. [Un exemple complet de fonctionnement](#partie-5)
6. [Difficultés rencontrées et corrections](#partie-6)
7. [Résultats et limites](#partie-7)
8. [Démonstration devant le professeur](#partie-8)
9. [Quinze questions possibles du professeur](#partie-9)
10. [Conclusion et résumé en cinq phrases](#partie-10)

<a id="partie-1"></a>
## Partie 1 — Présentation générale du projet

### Le problème de départ

Le projet s'appelle **WebCognitive Engine**, avec le sous-titre « Du corpus multi-formats au moteur de recherche sémantique et analytique ». C'est un projet universitaire individuel consacré aux **rançongiciels** : des logiciels malveillants qui bloquent l'accès aux données et réclament une rançon.

Les informations utiles existent dans des rapports PDF, des pages HTML enregistrées, des documents Word et des fichiers texte. Les lire séparément prend du temps. Une recherche limitée à un mot exact peut manquer une explication formulée autrement.

La problématique est donc : **comment rechercher dans ces documents hétérogènes et répondre à une question tout en montrant d'où viennent les informations ?** Un **corpus** est l'ensemble des documents utilisés comme base de connaissances. Celui du projet contient trente documents sur la cybersécurité des organisations.

### Ce que fait l'application

L'application extrait les textes, les nettoie et les découpe en passages. Elle transforme ces passages en représentations numériques pour rechercher des contenus proches du sens de la question. Elle propose ensuite une réponse construite avec des extraits retrouvés et des références vérifiables. Une seconde page permet d'explorer les statistiques du corpus.

Elle s'adresse à une personne qui souhaite consulter ce corpus : étudiant, enseignant ou utilisateur intéressé par la prévention et la gestion des rançongiciels. Il n'existe pas de système d'inscription ni de gestion de comptes utilisateurs. L'administration de l'index est une opération locale distincte et protégée.

Exemple : l'utilisateur demande « Comment une entreprise peut-elle se protéger contre les rançongiciels ? ». Le système recherche des passages et affiche des conseils avec des références. **Cette question précise reste évaluée comme partiellement couverte** : la réponse finale connue cite des actions concrètes, mais n'aborde pas toutes les mesures attendues. Une réponse citée n'est donc pas automatiquement complète.

Les fonctionnalités développées sont l'ingestion de quatre formats, la recherche sémantique, le RAG local avec citations et abstention, le chat avec historique de session, la consultation des sources, le dashboard filtrable et huit exports CSV. Une **abstention** signifie que le système préfère signaler le manque de preuves plutôt que construire une réponse insuffisamment étayée.

<a id="partie-2"></a>
## Partie 2 — Architecture générale

### Le parcours documentaire et le chat

Une **architecture** décrit les composants et la manière dont ils communiquent. Il faut distinguer la préparation du corpus, réalisée en amont, et la consultation quotidienne.

```mermaid
flowchart TD
    A[Documents PDF HTML DOCX TXT] --> B[Extraction et nettoyage]
    B --> C[JSON avec texte et provenance]
    C --> D[Chunking : petits passages]
    D --> E[Embeddings : vecteurs locaux]
    E --> F[ChromaDB : index existant]
    U[Utilisateur] --> S[Interface Streamlit]
    S --> G[FastAPI : question RAG]
    G --> H[Recherche des passages]
    H <--> F
    H --> I[Contexte et extraits admissibles]
    I --> J[Ollama : choix des extraits]
    J --> K[Validation du texte et des citations]
    K --> S
```

Le **chunking** est le découpage d'un texte en passages. Un **embedding** est un vecteur, c'est-à-dire une liste de nombres qui représente le contenu d'un texte pour comparer les textes entre eux. **ChromaDB** conserve les vecteurs, leurs passages et leurs métadonnées. Une **métadonnée** décrit une donnée : nom du fichier, format, identifiant ou page disponible.

**FastAPI** expose une **API**, une interface permettant à deux programmes de communiquer. Ici, Streamlit envoie une requête HTTP et reçoit du JSON, un format structuré lisible par les programmes. Un **endpoint** est une route précise de cette API, par exemple `/ask`.

Le **RAG**, pour *Retrieval-Augmented Generation*, recherche des informations documentaires avant de construire une réponse avec un modèle de langage. Un **LLM** est un modèle capable de traiter du langage naturel. **Ollama** exécute localement celui du projet, `llama3.2:latest`.

Une particularité importante de cette version : **Ollama choisit des identifiants d'extraits ; le programme assemble ensuite leur texte exact et leurs citations**. Il ne laisse pas le modèle rédiger librement une longue réponse. Le corpus n'est pas réencodé à chaque question : seule la nouvelle question est transformée en vecteur.

### Le parcours du dashboard

```mermaid
flowchart LR
    A[JSON traités] --> C[Analyses Pandas]
    B[Chunks et manifestes existants] --> C
    C --> D[GET analytics via FastAPI]
    D --> E[Dashboard Streamlit et Plotly]
    F[ChromaDB] --> G[GET stats via FastAPI]
    G --> H[Validation collection et état complet]
    H --> E
    E --> I[Huit exports CSV]
```

**Pandas** organise et calcule les statistiques dans des tableaux de données. **Plotly** produit les graphiques interactifs. Le dashboard utilise `/analytics` pour ses analyses et `/stats` pour vérifier le compteur vectoriel. **Streamlit n'ouvre pas ChromaDB directement.** Les données sources ne sont pas modifiées lorsqu'un utilisateur applique un filtre.

Les composants sont séparés pour simplifier le diagnostic : extraction dans `src/ingestion`, vectorisation dans `src/vectorization`, stockage dans `src/database`, logique dans `src/services`, routes dans `src/api`, analyses dans `src/analytics` et interface dans `frontend`.

<a id="partie-3"></a>
## Partie 3 — Présentation des huit étapes

### Étape 1 — Constitution du corpus

#### Objectif

Disposer d'une base documentaire cohérente avant d'introduire une IA. La qualité des réponses dépend d'abord de la présence d'informations utiles dans les documents.

#### Travail réalisé

Un corpus de cybersécurité a été constitué autour des rançongiciels : définitions, prévention, sauvegardes, groupes d'attaquants et gestion d'incident. Les documents comprennent notamment des ressources de l'ANSSI, du CERT-FR, de Cybermalveillance.gouv.fr et de la CNIL. Les originaux sont organisés par format dans `data/raw/pdf`, `html`, `docx` et `txt`.

Le cadrage universitaire demandait un corpus de trente à cinquante documents, une exécution locale et la traçabilité des sources. Le fichier du corpus intitulé « Cahier des charges » concerne une simulation de crise ANSSI : il ne faut pas le confondre avec le cahier des charges du projet informatique.

#### Technologies utilisées

Fichiers PDF, HTML, DOCX et TXT, organisation des dossiers, inventaires et contrôles de provenance. Git sert au suivi des versions du projet ; il ne remplace pas la remise séparée des modèles et des données locales.

#### Fonctionnement simple

Chaque original est conservé. Les étapes suivantes créent des fichiers dérivés sans remplacer l'original. Une empreinte **SHA-256**, une valeur calculée à partir des octets d'un fichier, permet de détecter une modification. Elle ne prouve pas, à elle seule, la fiabilité de son contenu.

#### Résultats obtenus

Le corpus traité comprend **30 documents : 12 PDF, 11 HTML, 4 DOCX et 3 TXT**. Ces effectifs ont été recomptés dans les JSON disponibles. Les droits de redistribution des documents restent à vérifier avant une diffusion publique du corpus.

#### Ce que j'ai appris

Définir un périmètre documentaire, organiser des fichiers hétérogènes et conserver leur provenance. Comprendre qu'un moteur fonctionne sur un corpus limité, et non sur toutes les connaissances possibles du domaine.

#### Comment l'expliquer au professeur

> J'ai commencé par réunir trente documents sur les rançongiciels et la cybersécurité des organisations. J'ai choisi quatre formats pour traiter un problème documentaire réaliste. J'ai conservé les fichiers originaux et leur provenance. Ce corpus constitue la limite de connaissances de mon application. Si une information n'y figure pas, je ne peux pas prétendre la fournir avec une source documentaire.

### Étape 2 — Parsing et nettoyage

#### Objectif

Obtenir du texte exploitable à partir des quatre formats. Le **parsing** consiste à lire la structure d'un fichier pour en extraire les informations utiles.

#### Travail réalisé

La classe `DocumentProcessor` coordonne `PDFExtractor`, `HTMLExtractor`, `DOCXExtractor` et `TXTExtractor`. Sa méthode `process_document()` choisit l'extracteur, applique `TextCleaner` et construit un document commun. `save_json()` sauvegarde ce résultat.

Les PDF sont traités page par page. L'extracteur HTML écarte notamment les scripts, styles et éléments de navigation, puis privilégie le contenu principal. Les DOCX demandent de lire aussi les tableaux et zones de texte. Les TXT nécessitent une gestion explicite de l'encodage, c'est-à-dire de la représentation des caractères et accents.

#### Technologies utilisées

Python, `pdfplumber`, BeautifulSoup, `python-docx`, lecture de texte et JSON. Les classes organisent les responsabilités ; les exceptions et journaux rendent les erreurs localisables. Un journal, ou **log**, enregistre ce que le programme a fait et les problèmes rencontrés.

#### Fonctionnement simple

Le texte brut est nettoyé sans réécrire son sens. Le JSON conserve notamment `source`, `source_path`, `document_id`, `metadata`, `raw_text`, `cleaned_text`, `nombre_caracteres` et les avertissements. Pour les PDF, il conserve aussi les pages et les positions du texte.

Un identifiant stable distingue un document d'un autre. Les positions permettent ensuite de retrouver l'origine d'un passage. Le programme n'invente pas une page pour un TXT ou un DOCX qui n'en fournit pas.

#### Résultats obtenus

Les **30 JSON** représentent **894 958 caractères nettoyés**. Le rapport de l'étape 2 documente 26 tests réussis. Neuf pages PDF sont signalées sans texte extractible ; cela ne suffit pas à les déclarer scannées. Aucun **OCR**, procédé qui reconnaît du texte dans une image, n'est implémenté.

#### Ce que j'ai appris

Développer des extracteurs spécialisés derrière une interface commune, traiter les erreurs sans masquer leur cause et construire un format de sortie réutilisable. Distinguer « texte extrait » et « document parfaitement restitué ».

#### Comment l'expliquer au professeur

> J'ai transformé les quatre formats en un même format JSON. J'ai créé un extracteur adapté à chaque type de fichier. J'ai ensuite nettoyé les textes tout en conservant leur source et les pages disponibles. Cette étape évite que les modules suivants aient à comprendre eux-mêmes les PDF ou les documents Word. J'ai aussi conservé les avertissements lorsque l'extraction est imparfaite.

### Étape 3 — Chunking et vectorisation

#### Objectif

Rechercher des passages précis plutôt qu'un document entier. Un long rapport contient plusieurs sujets ; un seul vecteur pour tout le rapport serait peu précis.

#### Travail réalisé

`TextChunker.create_chunks()` découpe le texte nettoyé et conserve identifiant, document, positions, pages et texte exact. La taille est mesurée en **caractères**, pas en mots ni en tokens. Un **token** est une unité de texte utilisée par le modèle, qui peut être un mot ou une partie de mot.

Trois configurations ont été comparées. `LocalEmbedder.encode_texts()` transforme les chunks retenus en vecteurs. `VectorizationPipeline` organise le traitement et la sauvegarde des artefacts, c'est-à-dire les fichiers produits par le pipeline.

#### Technologies utilisées

Python, NumPy et Sentence-Transformers avec le modèle local `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. NumPy manipule les matrices numériques. Une matrice d'embeddings contient un vecteur par chunk, dans un ordre contrôlé.

#### Fonctionnement simple

Dans **500/100**, la taille maximale visée est de 500 caractères et le chevauchement de référence est de 100 caractères. Le programme cherche des frontières de paragraphes, phrases ou mots : les longueurs réelles varient. Le chevauchement conserve du contexte entre passages voisins.

Le modèle produit 384 valeurs par passage. Les vecteurs sont **normalisés**, c'est-à-dire ramenés à une longueur numérique commune pour les comparaisons. Pour les entrées dépassant la limite du modèle, l'encodeur traite des fenêtres puis combine leurs représentations ; il évite une troncature silencieuse, sans garantir une conservation parfaite de toutes les relations du texte.

#### Résultats obtenus

| Configuration | Nombre de chunks vérifié | État documentaire |
|---|---:|---|
| 300/60 | 4 526 | Découpage disponible |
| 500/100 | 2 768 | Configuration vectorisée et indexée |
| 800/160 | 1 672 | Découpage disponible |

La configuration utilisée par l'application est **500/100**, avec **2 768 vecteurs de dimension 384**. Comparer trois découpages ne signifie pas que trois collections vectorielles ont été créées. Les embeddings validés ne sont pas recalculés pendant une recherche.

#### Ce que j'ai appris

Comprendre le compromis entre précision des passages et quantité de contexte. Contrôler l'alignement entre textes et vecteurs, les dimensions numériques et la reproductibilité des identifiants.

#### Comment l'expliquer au professeur

> J'ai découpé les documents en petits passages pour rechercher plus précisément. J'ai comparé trois tailles et conservé la configuration 500/100 pour l'index utilisé. Le chevauchement évite de perdre tout le contexte à la frontière de deux passages. J'ai obtenu 2 768 chunks représentés chacun par 384 nombres. Ces vecteurs sont réutilisés à chaque recherche, sans retraiter tout le corpus.

### Étape 4 — ChromaDB et FastAPI

#### Objectif

Conserver les vecteurs et proposer un accès uniforme aux fonctionnalités. L'interface web doit communiquer avec un service plutôt qu'accéder directement à tous les fichiers internes.

#### Travail réalisé

`ChromaStore` gère la base vectorielle. `IndexingService.index_documents()` charge les artefacts existants et contrôle leur cohérence. `SearchService.semantic_search()` transforme une requête en vecteur puis recherche les passages les plus proches.

L'API expose des routes HTTP et valide les entrées. Une requête contient une question et un nombre maximal de résultats, **top-K**. La distance **cosinus** compare les orientations de deux vecteurs ; une distance plus faible signifie qu'ils sont plus proches selon cette représentation. Ce n'est pas une probabilité de vérité.

#### Technologies utilisées

ChromaDB, FastAPI, Pydantic pour valider les schémas de données, Uvicorn pour exécuter le serveur et HTTP/JSON pour les échanges.

#### Fonctionnement simple

| Route | Ce qu'elle permet de comprendre |
|---|---|
| `GET /health` | État du service et indicateurs de disponibilité |
| `GET /stats` | Collection, vecteurs, documents, dimension et état de l'index |
| `POST /search` | Passages classés par proximité sémantique, sans réponse rédigée |
| `POST /index` | Opération administrative locale protégée |

`/index` est désactivé par défaut. Il exige une activation explicite, un secret suffisamment long dans `X-Admin-Token`, un client et un hôte locaux, ainsi que l'absence d'en-tête `Origin`. Le **HTTP 403 « Indexation administrative désactivée » était donc un refus de sécurité prévu**, pas la preuve d'une base vide.

Sur une collection déjà complète et conforme, le service vérifie le contenu sans réécrire les vecteurs. Les scénarios de création et de reprise sont testés dans des bases isolées avec les embeddings existants. On n'appelle pas `/index` pour une démonstration ordinaire.

#### Résultats obtenus

Les preuves récentes indiquent la collection **`webcognitive_500_100`**, **2 768 vecteurs**, **30 documents**, une dimension de **384**, une distance `cosine` et l'état **`complete`**. Les 64 tests de l'étape 4 sont inclus dans la dernière campagne globale.

#### Ce que j'ai appris

Séparer stockage et logique de service, définir des contrats HTTP, valider des données et protéger une opération sensible. Comprendre qu'une autorisation API et un droit Windows de lecture sont deux contrôles différents.

#### Comment l'expliquer au professeur

> J'ai stocké les vecteurs dans ChromaDB avec leurs textes et leurs métadonnées. J'ai ensuite développé une API FastAPI pour interroger ce stockage. La route search renvoie des passages et la route stats permet de vérifier l'état de l'index. J'ai protégé l'indexation administrative, qui n'est pas une fonction du chat. Le refus 403 obtenu sans activation est donc volontaire.

### Étape 5 — Recherche sémantique et RAG

#### Objectif

Passer d'une liste de passages à une réponse documentaire, en conservant la possibilité de vérifier chaque extrait et de refuser une réponse non étayée.

#### Travail réalisé

Le parcours RAG utilise une **recherche hybride** : la proximité de sens est complétée par les mots de la question et par les chunks voisins. Les termes rares, par exemple un nom de groupe d'attaquants, reçoivent davantage de poids. Cette pondération est fondée sur l'IDF : un mot présent dans peu de passages aide davantage à les distinguer.

Cette extension intervient dans `SearchService.rag_candidates()`. **La route `/search` conserve son classement vectoriel**. `ContextBuilder` sélectionne et assemble le contexte. `RAGService` prépare les extraits, appelle `OllamaClient` et valide la sélection.

#### Technologies utilisées

Sentence-Transformers pour la requête, ChromaDB pour les passages, calculs lexicaux Python et NumPy, Ollama avec `llama3.2:latest`, JSON et validations programmées.

#### Fonctionnement simple

Le contexte documentaire est limité à **12 000 caractères**. Le programme prépare au maximum **huit unités d'extraits** pour le modèle. Ollama reçoit la question et ce catalogue, puis renvoie un JSON contenant au maximum trois identifiants sélectionnés ou un signal d'information insuffisante.

`validate_citations()` vérifie que les identifiants existent et que chaque texte correspond exactement aux positions enregistrées dans une source retrouvée. La réponse est construite avec les extraits et les repères `[S1]`, `[S2]`, etc. Seules les sources citées restent dans `sources`. Les numéros peuvent donc ne pas être consécutifs.

Sans extrait admissible, en cas de sélection insuffisante ou de citations rejetées, le système ne publie pas une réponse affirmative normale. Certaines demandes de faits personnels sont refusées par une règle prudente : un corpus public ne contient pas les données privées du demandeur. Une panne d'Ollama est une erreur de service, distincte d'une abstention documentaire.

#### Résultats obtenus

| Évaluation des mêmes 16 questions | Avant | Après |
|---|---:|---:|
| Satisfaisantes | 3 | 13 |
| Partielles | 6 | 3 |
| Inadéquates | 5 | 0 |
| Refus injustifiés sur une question documentée | 2 | 0 |

Les trois questions hors corpus ont produit les trois abstentions attendues. Ce résultat ne signifie pas que le LLM a lui-même décidé les trois refus : les règles et la sélection des passages interviennent aussi. L'évaluation est limitée à des questions connues, avec les mêmes références et critères avant/après.

#### Ce que j'ai appris

Diagnostiquer séparément la récupération, le contexte, la sélection et l'abstention. Comprendre qu'un extrait exact peut rester peu pertinent, incomplet ou redondant, et qu'une vérification de citation ne remplace pas une évaluation humaine.

#### Comment l'expliquer au professeur

> J'ai relié la recherche documentaire à un modèle exécuté localement. J'ai amélioré la récupération avec les mots importants et les passages voisins. Dans la version finale, le modèle choisit des extraits et mon programme reconstruit leur texte exact avec les citations. J'ai obtenu treize réponses satisfaisantes sur les seize questions connues, contre trois auparavant. Je conserve trois réponses partielles et je ne présente pas ce résultat comme une garantie pour toutes les questions.

### Étape 6 — Interface Streamlit

#### Objectif

Rendre le moteur utilisable dans un navigateur sans demander à l'utilisateur d'écrire des requêtes HTTP.

#### Travail réalisé

`frontend/app.py` organise l'application. `APIClient` gère les échanges avec FastAPI, `ChatController` l'état de la conversation, `UIComponents` l'affichage et `SourceRenderer` les sources. L'interface présente une sidebar bleu nuit et une navigation commune entre **« Assistant IA » et « Dashboard »**.

Le chat conserve l'historique dans la session, propose quatre questions de départ, permet une nouvelle conversation et affiche les états de chargement et les erreurs. Les sources développables montrent le document, les pages disponibles, l'identifiant de chunk et le passage. Pour une source PDF, « ouvrir la source » signifie développer cette référence et son extrait : le composant actuel ne contient pas de lecteur du PDF original ni de lien local automatique.

#### Technologies utilisées

Streamlit, client HTTP `httpx`, schémas validés et styles de présentation. L'état de session conserve des informations entre les interactions de la même session navigateur.

#### Fonctionnement simple

Une question est placée dans une file d'envoi afin d'éviter les doubles soumissions, puis envoyée à `/ask`. Le résultat est ajouté à l'historique. Cet historique est un historique d'affichage : **il n'est pas transmis comme mémoire de conversation au LLM**. Une question de suivi doit donc être suffisamment explicite.

La navigation conserve les messages et les filtres appliqués du dashboard dans la session. Les extraits sont rendus comme du texte et non comme du HTML actif provenant des documents.

#### Résultats obtenus

La recette UI/UX du 16 novembre documente navigation, suggestions, sources et différentes tailles de fenêtre. Les tests récents de l'étape 6 sont au nombre de **62** dans la campagne globale du 26 novembre. Les captures historiques ci-dessous peuvent afficher les anciens intitulés, antérieurs au raccourcissement du menu en « Dashboard ».

Accueil du chat avec sidebar et suggestions (référence historique non jointe)

*Capture réelle de la refonte du 16 novembre 2026 : accueil, navigation et quatre suggestions.*

#### Ce que j'ai appris

Relier un front-end, la partie visible, à un back-end, le service de traitement. Gérer un état de session, les erreurs réseau et la provenance documentaire sans exposer des opérations administratives.

#### Comment l'expliquer au professeur

> J'ai créé une interface de chat accessible dans un navigateur. L'utilisateur peut saisir sa question ou partir d'une suggestion. J'affiche la réponse avec des sources développables pour permettre une vérification. J'ai conservé l'historique de la session et une navigation commune avec le dashboard. Cet historique facilite la lecture, mais il ne constitue pas une mémoire envoyée au modèle.

### Étape 7 — Dashboard Dataviz

#### Objectif

Comprendre le contenu et la structure du corpus à travers des statistiques et des graphiques. **Dataviz** signifie visualisation de données. Un **KPI** est un indicateur synthétique, par exemple le nombre de documents.

#### Travail réalisé

`AnalyticsService` coordonne les analyses de `CorpusAnalyzer`, `ChunkAnalyzer` et `KeywordAnalyzer`. Côté interface, `Dashboard` charge les réponses HTTP et `ChartComponents` construit les graphiques.

Le dashboard comporte quatre onglets : **Corpus**, **Passages**, **Mots-clés** et **Comparaison**. Il présente les formats, les volumes textuels, les documents les plus longs, les longueurs de chunks, les chunks par document, le vocabulaire et les configurations historiques.

#### Technologies utilisées

Pandas, Plotly, FastAPI et Streamlit. Les téléchargements utilisent le format **CSV**, un tableau texte ouvrable dans un tableur. Les cellules textuelles susceptibles d'être interprétées comme des formules sont neutralisées à l'export.

#### Fonctionnement simple

Les filtres de formats et documents définissent le sous-corpus affiché. Le filtre de mot-clé concerne les analyses lexicales. Les configurations de découpage décrivent le corpus global. Les filtres appliqués sont conservés lors d'un aller-retour vers le chat.

Un **cache** est une mémorisation temporaire qui évite de refaire immédiatement la même requête. Le cache analytique conserve au maximum quatre réponses réussies par session pendant 60 secondes. Les vues avec avertissements ne sont pas conservées. Le compteur `/stats` a son propre cache de 60 secondes, y compris quand il est indisponible. L'expiration est contrôlée à l'interaction suivante, sans actualisation automatique en arrière-plan.

« Actualiser les analyses » efface les deux caches, puis relit les données sans effacer les filtres. Le compteur de vecteurs n'est affiché que si `/stats` fournit une collection attendue et un état `complete`. Sinon, il indique « Non disponible ». Il reste global même lorsque l'on filtre les documents.

#### Résultats obtenus

La recette navigateur du **26 novembre 2026** confirme **30 documents, 894 958 caractères, 2 768 chunks et 2 768 vecteurs**. Le dernier compteur vient de `/stats`, sans valeur codée en dur et sans ouverture de ChromaDB depuis Streamlit. `/analytics` continue de fournir les autres indicateurs ; son champ `indexed_vectors` peut rester nul.

Les huit exports sont : **résumé, formats, statistiques des chunks, documents et chunks, histogramme, mots-clés affichés, thèmes, configurations du corpus**. Ils correspondent aux données affichées, avec les exceptions globales expliquées. Le CSV résumé conserve les données analytiques d'origine : l'ajout du KPI ne le transforme pas en export de `/stats`.

Dashboard avec compteur de vecteurs corrigé (référence historique non jointe)

*Capture réelle du 26 novembre 2026 : le compteur vérifié de 2 768 vecteurs apparaît à côté des 2 768 chunks.*

#### Ce que j'ai appris

Calculer et représenter des statistiques, conserver la cohérence des filtres et des exports, limiter les appels réseau et distinguer une donnée indisponible d'une valeur nulle. Une fréquence de mot ne représente pas une évolution chronologique de la menace.

#### Comment l'expliquer au professeur

> J'ai ajouté un dashboard pour explorer le corpus sans passer par une question au chat. Il est organisé en quatre onglets avec des filtres et huit exports CSV. Pandas calcule les statistiques et Plotly les représente. J'ai corrigé le compteur vectoriel en récupérant les statistiques vérifiées de l'API. Les filtres changent les analyses documentaires, mais le nombre de vecteurs reste le total global de la collection.

### Étape 8 — Finalisation et validation

#### Objectif

Vérifier le fonctionnement d'ensemble, documenter les limites et préparer une démonstration compréhensible.

#### Travail réalisé

Les tests ont couvert les composants séparés et leurs interactions. Un **test unitaire** vérifie une fonction ou une classe isolée ; un **test d'intégration** vérifie que plusieurs composants fonctionnent ensemble. Des contrôles manuels ont complété les assertions automatiques sur les réponses et l'interface.

Les tests sensibles utilisent des données temporaires et des copies de ChromaDB. Les empreintes contrôlent la conservation des artefacts. L'évaluation RAG distingue fidélité du texte cité et complétude de la réponse. Les guides, rapports de validation, captures et supports de soutenance rendent les résultats consultables.

#### Technologies utilisées

Pytest, clients de test API, intégrations locales réelles avec Ollama et Streamlit, rapports XML/JSON/CSV et documentation Markdown. Le rapport universitaire final dispose aussi d'une source Word et d'un export PDF.

#### Fonctionnement simple

La suite automatique vérifie des comportements attendus : paramètres invalides, erreurs, découpage, index cohérent, citations, cache, interface et exports. Les intégrations réelles doivent être explicitement activées dans les campagnes qui les utilisent. Le nombre de tests passés ne mesure pas directement la qualité de toutes les futures réponses.

Le rapport universitaire de 58 pages explique les huit étapes avec 25 figures et 13 tableaux numérotés. Son contrôle de pagination est documentaire ; ce n'est pas une nouvelle campagne fonctionnelle de l'application.

#### Résultats obtenus

La dernière campagne globale disponible est celle du **26 novembre 2026 : 332 tests réussis, 0 échec, 0 erreur et 0 ignoré**, en environ **304,22 secondes**. Le XML donne 304,212 secondes. Elle remplace comme référence les campagnes historiques de 321 ou 311 tests : leurs effectifs ne s'additionnent pas.

| Étape testée | Réussites de cette campagne |
|---|---:|
| 2 | 26 |
| 3 | 35 |
| 4 | 64 |
| 5 | 58 |
| 6 | 62 |
| 7 | 79 |
| 8 | 8 |
| **Total** | **332** |

Ces résultats sont issus du fichier XML existant, relu pour cette documentation. **Aucun test applicatif n'a été relancé pendant la rédaction de ce fichier.**

#### Ce que j'ai appris

Construire une validation reproductible, conserver les résultats avant/après et expliquer les limites sans les masquer. Préparer une restitution où chaque chiffre important peut être relié à une preuve.

#### Comment l'expliquer au professeur

> J'ai terminé par des tests automatiques et une revue des réponses réelles. La dernière campagne disponible contient 332 tests réussis, avec les intégrations réelles activées. J'ai distingué ces vérifications techniques de l'évaluation humaine du RAG. J'ai conservé les résultats initiaux et les limites restantes. J'ai enfin préparé les guides et le rapport pour expliquer le fonctionnement pendant la soutenance.

<a id="partie-4"></a>
## Partie 4 — Technologies utilisées

| Technologie | Rôle concret dans WebCognitive Engine |
|---|---|
| Python 3.10 | Classes, extraction, traitements, API et outils de validation |
| pdfplumber | Extraction des textes PDF et repérage des pages |
| BeautifulSoup | Lecture HTML et retrait des éléments parasites explicites |
| python-docx | Lecture DOCX ; également utilisé pour la génération documentaire Word |
| NumPy | Matrices et contrôles numériques des vecteurs |
| Sentence-Transformers | Encodage des passages et des nouvelles questions |
| Hugging Face | Écosystème du modèle d'embedding chargé depuis le cache local |
| ChromaDB | Persistance des vecteurs, textes et métadonnées |
| FastAPI | API HTTP pour recherche, RAG, statistiques et administration protégée |
| Pydantic | Validation de la forme et des types des données échangées |
| Uvicorn | Exécution du serveur FastAPI |
| Ollama / Llama 3.2 | Exécution locale du LLM et sélection d'extraits |
| Streamlit | Chat, navigation, sources et dashboard dans le navigateur |
| httpx | Appels HTTP de l'interface vers l'API |
| Pandas | Calculs et organisation des tableaux analytiques |
| Plotly | Graphiques interactifs |
| Pytest | Tests unitaires et d'intégration |
| Git | Suivi des versions ; aucun commit effectué pour cette documentation |

Les bibliothèques évitent de réimplémenter des formats complexes ou une base vectorielle. Le développement propre au projet porte sur leur coordination, les contrôles, les contrats de données, les choix de contexte et l'expérience utilisateur.

L'application fonctionne localement avec les modèles et fichiers préparés. Cela limite les transferts vers un service d'IA cloud pendant l'utilisation. Cela ne prouve ni une sécurité absolue ni l'absence de tout accès réseau de l'ordinateur. Une nouvelle installation nécessite de préparer les dépendances et les modèles.

<a id="partie-5"></a>
## Partie 5 — Exemple complet de fonctionnement

### Une vraie question et une vraie réponse

Exemple `q005` de la comparaison RAG (référence historique non jointe) : **« Pourquoi faut-il tester régulièrement ses sauvegardes et comment le faire ? »** Cette réponse appartient à la campagne archivée des 15–16 novembre ; elle n'a pas été regénérée pour ce document.

1. **Saisie.** L'utilisateur écrit la question dans Streamlit. `ChatController` prépare l'envoi.
2. **Requête.** `APIClient` appelle `POST /ask` avec la question et `top_k`, la limite de sources distinctes souhaitée. Le service peut examiner davantage de candidats que cette limite.
3. **Récupération.** `SearchService.rag_candidates()` combine proximité sémantique, mots importants et voisinage documentaire, en réutilisant les vecteurs existants.
4. **Contexte.** `ContextBuilder` assemble des passages bornés. `RAGService` construit puis concentre le catalogue d'extraits.
5. **Sélection.** Ollama renvoie les identifiants d'extraits choisis. Il ne reçoit pas les trente documents entiers.
6. **Vérification.** Le programme contrôle les identifiants, les positions, les textes et la limite de sources. Il assemble les extraits exacts et leurs citations.
7. **Affichage.** Streamlit affiche la réponse et seulement les sources citées. L'utilisateur peut ouvrir chaque référence pour vérifier le passage.

Voici la **réponse complète archivée**, avec ses retours à la ligne et son défaut d'extraction conservés :

> Parfois, le processus de sauvegarde ne s’effectue pas correctement. Aussi, assurez-vous régulièrement que votre sauvegarde fonctionne, par exemple, en la copiant dans le système original. [S4]
>
> Vérifiez qu’elle est bien activée et que
> la fréquence de vos sauvegardes est
> adaptée à vos besoins. Si vous n’utilisez
> pas de solution dédiée, réalisez des
> sauvegardes manuelles régulièrement. [S5]
>
> E ffectuer des sauvegardes et vérifier régulièrement leur intégrité et la capacité de les restaurer (voir la fiche n°17 - Sauvegarder). [S11]

| Citation | Document réel | Page | Identifiant du chunk |
|---|---|---|---|
| S4 | `03_cybermalveillance_sauvegardes.html` | Non déterminée | `83015c0a3cf03fb818ca0d047569e33b20ef20aa3a19745e194037b9c540ca49` |
| S5 | `03_cybermalveillance_sauvegardes.html` | Non déterminée | `992716c7b9fda16428a9833287049e2a8bc2cafc5a0b445c2c5439c89f69c8b3` |
| S11 | `cnil_guide_securite_personnelle_2024.pdf` | 24 | `0b5c262c7f3e47be3736ae3a58d70c5a0118e870ec9effc308198df646d70ad8` |

La revue classe cette réponse comme satisfaisante : le risque d'échec d'une sauvegarde et une méthode de vérification sont présents. Elle note aussi des conseils redondants. Il faut expliquer ce défaut au lieu de présenter la réponse comme parfaitement synthétique. La formule maladroite « E ffectuer » vient du texte extrait et illustre une limite de nettoyage.

Conversation avec citations documentaires (référence historique non jointe)

*Capture réelle du 16 novembre : exemple d'affichage d'une conversation citée. Elle illustre le composant ; ce n'est pas une capture de la question q005 ci-dessus.*

Consultation d'une source PDF (référence historique non jointe)

*Capture réelle de la recette UI : référence PDF développée, avec sa page et son passage extrait. Ce n'est pas un lecteur du fichier PDF original. Le document montré est distinct de l'exemple q005.*

<a id="partie-6"></a>
## Partie 6 — Difficultés rencontrées et corrections

| Difficulté | Cause ou enjeu | Correction et limite actuelle |
|---|---|---|
| Formats différents | Un même lecteur ne sait pas extraire correctement PDF, HTML, DOCX et TXT | Extracteurs spécialisés et JSON commun ; certaines mises en page restent imparfaites |
| HTML parasite | Menus, scripts et éléments annexes mélangés au texte | Retrait des balises indésirables et priorité au contenu principal ; le nettoyage ne garantit pas un texte parfait |
| Permissions Windows | Le compte du serveur pouvait ne pas lire les manifestes et chunks | Diagnostics sous le compte réel ; corrections ciblées historiques documentées ; aucune ACL modifiée pendant cette rédaction |
| HTTP 503 de `/search` | Artefacts non lisibles ou état du service indisponible | Erreurs distinguées et diagnostics d'accès ; un 503 n'est pas automatiquement une absence d'embeddings |
| Refus de `/index` | Administration volontairement désactivée | Maintien des protections ; tests d'administration sur bases isolées, sans activation pour la démonstration |
| Réponses RAG inadéquates | Passage absent du contexte, mauvaise sélection, extrait tronqué ou refus excessif | Recherche hybride, voisinage, catalogue d'extraits et validation ; trois réponses partielles subsistent |
| Anciennes instances | Un serveur conservait le module déjà importé ou l'interface appelait une autre API | Comparaison des ports, paramètres et identifiants d'instance, puis redémarrage ciblé documenté |
| Statistiques de chunks indisponibles | Lecture refusée et ancien cache pouvant conserver un état dégradé | Diagnostic distinct absent/refusé, nouvelle tentative après vue dégradée et actualisation explicite |
| KPI vecteurs absent | `/analytics` renvoyait un compteur nul alors que `/stats` le fournissait | Lecture HTTP de `/stats`, contrôle collection/état, cache distinct et affichage vérifié le 26 novembre |

Les ports historiques 8770, 8771, 8503 ou 8504 correspondent à des instances de diagnostic. La paire de démonstration documentée est **8000 pour FastAPI et 8501 pour Streamlit**. Un succès sur un ancien port ne valide pas le serveur réellement appelé par le navigateur. La sidebar permet de vérifier l'URL de l'API, sa révision analytique et son identifiant d'instance.

Un autre enseignement concerne ChromaDB : même ouvrir une base peut modifier des tables internes SQLite. Les validations finales ont donc travaillé sur des copies. Il faut distinguer la conservation logique des documents et vecteurs de l'égalité physique de tous les octets du fichier de base.

<a id="partie-7"></a>
## Partie 7 — Résultats et limites

### Bilan vérifié

| Élément | Résultat confirmé et portée |
|---|---|
| Corpus | 30 documents dans quatre formats |
| Texte nettoyé | 894 958 caractères dans les JSON existants |
| Index de référence | 2 768 chunks/vecteurs, dimension 384, collection complète dans la recette récente |
| RAG local | 13 réponses satisfaisantes et 3 partielles sur 16 questions connues |
| Hors corpus | 3 abstentions attendues sur les 3 cas de l'évaluation |
| Citations | Extraits exacts, identifiants et provenance contrôlés ; sources non citées retirées |
| Interface | Chat, quatre suggestions, historique de session, sources et navigation commune |
| Dashboard | Quatre onglets, huit graphiques et huit exports ; KPI vectoriel corrigé |
| Tests | 332 réussites dans la campagne globale du 26 novembre |
| Restitution | Guides, preuves de validation, rapport PDF/Word et préparation de soutenance |

La **fidélité** signifie que le texte affiché respecte sa source. La **pertinence** signifie qu'il répond à la question. La **complétude** signifie qu'il couvre les aspects attendus. Ces trois propriétés doivent être examinées séparément.

### Ce qui reste limité

Les trois réponses partielles concernent les canaux d'hameçonnage, la prévention générale et les preuves à conserver après incident. Certaines réponses contiennent des répétitions, des en-têtes ou des compléments inutiles. Les 16 questions étaient connues pendant les corrections : le passage de 3 à 13 réponses satisfaisantes ne démontre pas la même performance sur de nouvelles questions.

L'installation complète sur une machine neuve n'a pas été validée. Les modèles et artefacts doivent être présents localement. Les performances dépendent de la machine et du chargement des modèles ; aucune latence universelle n'est garantie. Les droits de redistribution des documents, la licence du projet et une conformité complète d'accessibilité ne sont pas établis.

Les fréquences lexicales n'utilisent pas une lemmatisation générale, c'est-à-dire un regroupement complet de toutes les formes d'un mot. Les synonymes français/anglais ne sont pas fusionnés artificiellement. Les graphiques héritent des limites de l'extraction. Enfin, les références ne garantissent pas l'actualité juridique ou technique de tous les documents du corpus.

### Où vérifier les preuves

- Validation du parsing (référence historique non jointe), du chunking (référence historique non jointe) et de l'indexation protégée (référence historique non jointe).
- Comparaison des réponses RAG (référence historique non jointe) et validation de la révision (référence historique non jointe).
- Recette UI/UX (référence historique non jointe) et diagnostic des anciennes instances (référence historique non jointe), en tenant compte de leurs dates et des corrections ultérieures.
- Preuve du KPI et de l'actualisation (référence historique non jointe), campagne Pytest récente (référence historique non jointe).
- [Rapport universitaire PDF](rapport-WebCognitive.pdf), source Word (référence historique non jointe) et vérification documentaire (référence historique non jointe).

Les anciens rapports sont conservés pour la traçabilité. Lorsqu'un ancien guide dit que le compteur vectoriel est indisponible ou cite 321 tests, les preuves du 26 novembre et le code actuel sont prioritaires.

<a id="partie-8"></a>
## Partie 8 — Démonstration devant le professeur

### Un parcours court et vérifiable

1. **Présenter le besoin.** Expliquer que l'on souhaite retrouver et citer des informations dans des documents de formats différents.
2. **Montrer le corpus.** Ouvrir les quatre dossiers de formats ou leur inventaire ; annoncer les trente documents et la thématique.
3. **Poser une question précise.** Par exemple : « Pourquoi faut-il tester régulièrement ses sauvegardes et comment le faire ? ». Ne pas promettre une réponse identique mot pour mot à une campagne passée.
4. **Lire la réponse.** Distinguer le contenu utile, les citations et les éventuelles répétitions. Expliquer que l'historique reste dans la session.
5. **Ouvrir une source.** Développer la référence pour montrer document, passage et identifiant. Pour un PDF, choisir une réponse qui cite réellement un PDF et vérifier la page disponible. Si l'on souhaite comparer avec le fichier original, l'ouvrir séparément depuis le corpus dans un lecteur PDF.
6. **Passer au Dashboard.** Vérifier les quatre compteurs sans filtre, puis appliquer un filtre documentaire. Expliquer que le total de vecteurs reste global.
7. **Expliquer un graphique.** Le graphique des formats montre la composition du corpus ; l'histogramme des chunks montre des longueurs en caractères. Télécharger un CSV et le comparer au tableau visible.
8. **Présenter les validations.** Ouvrir le XML ou le bilan des 332 tests, puis le tableau RAG. Terminer par une limite concrète et une perspective.

Une démonstration facultative de l'abstention peut utiliser une question hors corpus, par exemple la météo de demain à Tokyo. Il faut la présenter comme un essai, pas comme la preuve que toutes les questions hors corpus seront toujours parfaitement détectées. Ne pas démontrer `/index` sur la base de production.

Analyses des mots-clés (référence historique non jointe)

*Capture réelle de la recette UI du 16 novembre : analyse lexicale. Les valeurs correspondent au corpus et à la sélection de cette capture.*

Comparaison documentaire et exports (référence historique non jointe)

*Capture réelle de la refonte : tableau comparatif et accès aux exports CSV.*

### Préparer l'environnement sans retraiter les données

Le guide d'installation (référence historique non jointe) et le lanceur local (référence historique non jointe) décrivent les prérequis. Pour la démonstration, utiliser une **copie ChromaDB déjà préparée**, sans recalculer les embeddings. Les deux ports doivent être libres.

```powershell
Set-Location 'PROJECT_ROOT'
& '..\WebCognitive\.venv\Scripts\python.exe' scripts/start_local.py --db '.\data\demo_chroma'
Start-Process 'http://127.0.0.1:8501'
```

Cette commande suppose que `data/demo_chroma` contient une copie existante utilisable. Le lanceur refuse la base de production et les ports occupés. Ollama doit être actif ; `ollama serve` ne doit être lancé dans un autre terminal que si le service n'écoute pas déjà sur son port. Ces commandes sont fournies pour la préparation ; elles n'ont pas été exécutées pendant cette mission documentaire.

### Speech général d'environ deux minutes

> Mon projet s'appelle WebCognitive Engine. Il répond à un problème simple : comment retrouver une information fiable dans plusieurs documents de formats différents, puis comprendre d'où vient la réponse ? J'ai choisi le thème des rançongiciels et de la cybersécurité des organisations.
>
> J'ai constitué un corpus de trente documents en PDF, HTML, Word et texte. J'ai développé des extracteurs pour produire des fichiers JSON communs, avec le texte nettoyé et sa provenance. J'ai ensuite découpé ces textes en passages et créé des représentations numériques locales. La configuration utilisée comprend 2 768 chunks de dimension vectorielle 384, enregistrés dans ChromaDB.
>
> FastAPI relie le moteur à une interface Streamlit. L'utilisateur pose une question, la recherche combine le sens des textes et leurs mots importants, puis Ollama sélectionne des extraits. Mon programme vérifie ces extraits et construit la réponse avec ses citations. Il peut aussi s'abstenir si les informations sont insuffisantes.
>
> J'ai ajouté un dashboard en quatre onglets pour explorer les formats, les volumes, les passages et les mots-clés. Il propose des filtres et huit exports CSV. Le compteur de vecteurs est obtenu depuis les statistiques vérifiées de l'API.
>
> La dernière campagne technique disponible comporte 332 tests réussis. Sur les seize questions connues de l'évaluation RAG, les réponses satisfaisantes sont passées de trois à treize. Il reste trois réponses partielles et parfois des répétitions. Ma prochaine priorité serait donc de tester de nouvelles questions et de réduire les extraits inutiles, tout en conservant la traçabilité des sources.

<a id="partie-9"></a>
## Partie 9 — Quinze questions possibles du professeur

### 1. Pourquoi avoir choisi ce sujet ?

Les rançongiciels demandent de consulter des ressources techniques fiables et variées. Ce thème permet de traiter un besoin documentaire concret tout en expérimentant extraction, recherche et explication avec sources. Le projet reste un assistant de consultation, pas un outil de détection d'attaques.

### 2. Pourquoi Python ?

Python propose des bibliothèques adaptées à l'extraction, aux modèles de langage, aux tableaux et aux API. J'ai pu utiliser le même langage pour coordonner les différentes étapes. Les classes séparent les responsabilités et facilitent les tests.

### 3. Qu'est-ce que le chunking ?

C'est le découpage du texte en passages plus petits. Il permet de retrouver une information précise plutôt que de sélectionner tout un rapport. Dans mon projet, les limites sont exprimées en caractères et les passages voisins se chevauchent pour garder du contexte.

### 4. Qu'est-ce qu'un embedding ?

C'est une liste de nombres calculée par un modèle pour représenter un texte. Deux textes proches peuvent obtenir des vecteurs proches, même sans employer exactement les mêmes mots. Le modèle utilisé produit 384 valeurs par texte ; cette proximité ne garantit pas qu'une réponse soit correcte.

### 5. Pourquoi ChromaDB ?

ChromaDB permet de conserver les vecteurs avec leurs textes et métadonnées, puis de rechercher les voisins d'une question. Je peux ainsi retrouver un passage et sa provenance dans une même opération de recherche. Le stockage est local et persistant.

### 6. À quoi sert FastAPI ?

FastAPI expose les fonctions du moteur par des routes HTTP. Streamlit peut appeler `/ask`, `/search`, `/analytics` ou `/stats` sans gérer lui-même ChromaDB. Les schémas valident les entrées et les erreurs sont renvoyées avec un statut explicite.

### 7. Qu'est-ce que le RAG ?

Le RAG recherche des documents avant de construire une réponse avec un modèle. Dans ma version, Ollama choisit des extraits prédéfinis et le programme restitue leur texte exact. Cela améliore la traçabilité, mais ne garantit pas que tous les aspects de la question soient couverts.

### 8. Pourquoi Ollama ?

Ollama permet d'exécuter Llama 3.2 localement avec une interface accessible depuis Python. Il évite de dépendre d'une API d'IA cloud pour chaque question. Il faut néanmoins disposer du modèle et de ressources matérielles suffisantes sur la machine.

### 9. Pourquoi Streamlit ?

Streamlit permet de développer rapidement une interface en Python. J'ai pu y intégrer le chat, les sources, les filtres, les graphiques et les téléchargements. L'état de session conserve l'historique affiché et les filtres lors de la navigation.

### 10. Pourquoi Pandas et Plotly ?

Pandas calcule les statistiques et prépare les tableaux. Plotly les transforme en graphiques interactifs avec des infobulles. J'utilise les mêmes données pour les tableaux et les exports afin de conserver des résultats cohérents.

### 11. Comment fonctionne la recherche hybride ?

Elle complète la proximité vectorielle avec le recouvrement des mots de la question, en donnant davantage de poids aux termes rares. Elle examine aussi les passages voisins pour ne pas perdre une explication située juste après un chunk. Cette extension concerne le parcours RAG ; `/search` reste une recherche sémantique vectorielle.

### 12. Comment vérifiez-vous les sources ?

Chaque extrait sélectionné possède un identifiant, une source et des positions de début et de fin. Le programme vérifie que le texte correspond exactement à cette portion d'un passage retrouvé. Il ne conserve que les sources citées et n'invente pas de page lorsqu'elle n'est pas disponible. Une revue humaine reste nécessaire pour juger pertinence et complétude.

### 13. Que se passe-t-il pour une question hors corpus ?

Le système peut s'abstenir lorsqu'il ne dispose pas d'extraits admissibles ou que la sélection signale un manque de preuves. Une règle refuse aussi certaines demandes de faits privés absents du corpus public. Les trois cas négatifs évalués ont donné l'abstention attendue, mais ce petit jeu ne garantit pas tous les cas possibles.

### 14. Comment avez-vous testé l'application ?

J'ai combiné des tests unitaires, des tests API, des intégrations réelles et une revue manuelle des réponses et de l'interface. La dernière campagne archivée compte 332 réussites et aucun test ignoré. Les tests sensibles travaillent sur des copies ou des répertoires temporaires. L'évaluation RAG mesure séparément la qualité documentaire sur seize questions connues.

### 15. Quelles sont les limites du projet ?

Trois réponses évaluées restent partielles et certains extraits sont redondants. Le corpus est limité, l'extraction est imparfaite et l'application ne réalise pas d'OCR. L'installation sur une machine neuve et la généralisation à de nouvelles questions restent à valider. Je souhaite améliorer le classement et tester un jeu indépendant sans perdre la fidélité des citations.

<a id="partie-10"></a>
## Partie 10 — Conclusion

WebCognitive Engine réalise une chaîne documentaire complète : ingestion multi-format, préparation des passages, recherche locale, réponses sourcées et exploration analytique. Sa valeur ajoutée est de relier une information affichée à un passage consultable, tout en proposant une vue synthétique du corpus.

Le projet a permis de pratiquer la programmation orientée objet, l'extraction documentaire, les représentations vectorielles, la conception d'API, les modèles locaux, les interfaces web et les tests. Les améliorations futures doivent surtout viser la complétude des réponses, la réduction de la redondance, l'évaluation sur de nouvelles questions et la portabilité vers une machine neuve. Ce sont des perspectives, pas des fonctionnalités déjà validées.

### Le projet en cinq phrases

1. J'ai développé une application locale pour consulter trente documents de cybersécurité dans quatre formats.
2. J'ai extrait et découpé leurs textes pour créer un index de 2 768 passages représentés par des vecteurs de dimension 384.
3. La recherche et Ollama permettent de construire des réponses à partir d'extraits vérifiés avec leurs citations.
4. Une interface Streamlit et un dashboard à quatre onglets rendent les réponses et les statistiques accessibles.
5. Les résultats techniques et documentaires sont vérifiés sur un périmètre défini, avec trois réponses RAG encore partielles et des perspectives clairement identifiées.
