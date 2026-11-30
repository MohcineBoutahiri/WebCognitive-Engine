# Préparer les données et modèles

Le dépôt est destiné à la consultation universitaire du code et des documents. Les données originales de tiers, leurs textes dérivés, les embeddings, les modèles et ChromaDB ne font pas partie de la sélection proposée. Leur accessibilité publique ne démontre pas un droit de redistribution.

## Réception d'artefacts autorisés — voie recommandée

Demander au responsable du projet une remise séparée compatible avec les droits applicables : JSON sous `data/processed`, trois découpages sous `data/vectorized`, matrice et manifeste 500/100, puis **copie** de la base sous `data/demo_chroma`. Les identifiants, dimensions, modèle et empreintes doivent correspondre. Ne pas mélanger des bundles de campagnes différentes.

Le bundle utilisé comporte `manifest.json`, `chunks.jsonl` et `embeddings.npy`. Son modèle est `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, sa dimension 384 et sa collection `webcognitive_500_100`. Les 2 768 vecteurs sont un résultat de ce corpus, pas une constante à imposer à de nouvelles données. Un changement de corpus nécessite une nouvelle préparation et une nouvelle évaluation.

Le compte exécutant FastAPI doit pouvoir lire les artefacts. Le jeton administratif ne modifie pas les permissions Windows. Aucun changement d'ACL ou recalcul n'est effectué par cette documentation.

## Modèles locaux

Préparer Ollama et `llama3.2:latest` selon le README. Pour préparer explicitement le cache de l'encodeur dans le nouvel environnement :

```powershell
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', trust_remote_code=False)"
```

Cette commande nécessite un accès réseau et télécharge les poids si absents ; elle ne calcule pas les embeddings du corpus. Elle n'a pas été exécutée pendant l'audit de publication. Vérifier les conditions du modèle avant de redistribuer ses fichiers. Les recherches ordinaires chargent ensuite le cache local, sans téléchargement implicite.

## Reconstitution éventuelle d'un corpus

L'[inventaire](publication_assets/inventaire_sources.csv) décrit les trente originaux par nom, format, taille, empreinte et URL canonique lorsqu'elle est identifiée. Un champ URL vide indique une source à retrouver, pas une invitation à inventer le lien. Les fichiers TXT peuvent être des adaptations locales dont la reconstruction exacte exige les informations d'origine. Aucun téléchargement automatique ni équivalence octet pour octet n'est garanti.

Sur **une nouvelle copie de travail**, avec documents légalement obtenus et après décision explicite de reconstruire, les lanceurs existants organisent la préparation : `run_step2.py --raw data/raw` extrait les textes ; `run_step3.py --mode compare` compare les découpages ; le mode `all` de l'étape 3 encode la configuration choisie. L'indexation initiale est une opération administrative distincte, à effectuer uniquement sur une nouvelle base. Ne pas exécuter ces préparations sur les données validées pour une simple démonstration.

L'audit n'exécute aucune de ces opérations. Il ne livre pas de paquet de données, ne réindexe pas la base et ne prétend pas qu'une installation complète sur machine neuve a été validée.

## Consultation et arrêt

Les commandes du README utilisent seulement des chemins relatifs à la racine et une copie `data/demo_chroma`. L'API écoute sur 127.0.0.1:8000, Streamlit sur 127.0.0.1:8501 et Ollama sur 127.0.0.1:11434. `/index` reste désactivé pour la consultation. Arrêter les serveurs lancés au premier plan par `Ctrl+C`.
