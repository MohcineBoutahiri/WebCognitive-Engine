# Vérifications pour la préparation GitHub

Audit du 30 novembre 2026. Ce document distingue l'état actuel des preuves historiques et n'annonce aucune publication.

## Constat sur les données et les preuves

Les fichiers locaux permettent de recompter 30 JSON documentaires, 12 PDF / 11 HTML / 4 DOCX / 3 TXT et 894 958 caractères nettoyés. Les découpages comportent 4 526, 2 768 et 1 672 chunks ; le manifeste 500/100 déclare 384 dimensions. Le rapport universitaire conservé et sa capture de dashboard documentent les 2 768 vecteurs et l'état complet de la recette historique. Aucun client ChromaDB ni endpoint réel n'a été ouvert pendant cette préparation.

Le dossier historique `reports/` et plusieurs documents de validation et captures ne sont plus présents. Trois suppressions sont déjà visibles dans Git au début de l'audit : `docs/step3_guide.md`, `docs/validation_step2.md` et `docs/validation_step3.md`. Elles sont conservées. Les 332 réussites historiques et les 13 réponses RAG satisfaisantes sur 16 sont attribuées aux rapports conservés ; le XML et les traces brutes correspondants ne sont plus directement vérifiables. Aucun faux rapport de 332 tests n'est créé.

## Tests réellement exécutés ici

Sélection ciblée sans modèle ni ouverture de la base de production : client HTTP, contrôleur de chat, sources, cache de session, analyses et exports CSV. Deux cas lisent les JSON et chunks documentaires existants ; les autres utilisent des fixtures temporaires. La sélection de 89 cas ne peut donc pas réussir intégralement dans un clone sans données.

**Résultat final : 89 réussites en 6,44 secondes**, sans erreur. La première passe a donné 60 réussites et 29 erreurs de création du répertoire temporaire, car le parent `.test-runs` avait disparu. Après création de ce parent, la même sélection a été rejouée dans un nouveau dossier et a réussi. Aucun code applicatif ni test n'a été modifié. Les deux XML originaux de cette vérification sont conservés localement dans `.cache/publication/` ; ils ne sont pas présentés comme une campagne globale.

Une [copie publiable du XML final](publication_assets/pytest_publication.xml) conserve les résultats, cas et durées en retirant uniquement le nom de machine. Les résultats originaux restent inchangés.

```powershell
New-Item -ItemType Directory -Force .test-runs | Out-Null
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m pytest -q tests/test_step6/test_api_client.py tests/test_step6/test_chat_controller.py tests/test_step6/test_sources.py tests/test_step7/test_session_cache.py tests/test_step7/test_analysis.py tests/test_step8/test_exports.py --basetemp=.test-runs/publication-review
```

## Contrôles de publication

Le fichier [audit_resume.json](publication_assets/audit_resume.json) et l'[inventaire classé](publication_assets/selection_fichiers.csv) donnent les contrôles de syntaxe Python, motifs de secrets, chemins personnels, taille, intégrité et historique. La liste [fichiers_a_publier.txt](publication_assets/fichiers_a_publier.txt) représente les candidats A, pas des fichiers déjà indexés ou poussés.

La recherche de secrets utilise des signatures connues et une inspection des fichiers textuels et textes PDF ; elle n'est pas une certification exhaustive, et les images ne passent pas par OCR. Aucune valeur potentiellement secrète n'est copiée dans le rapport. Les liens du nouveau README et des copies documentaires sont contrôlés ; les références historiques indisponibles sont signalées dans les copies Markdown. Les PDF originaux sont conservés.

Les données, source applicative, interface et tests sont comparés aux empreintes initiales. Le nouveau README et `.gitignore` sont les fichiers existants modifiés volontairement pour cette mission. L'ancien contenu est conservé dans le cache local ignoré.

## Réserves avant création ou push

Le commit initial contient 30 documents tiers. Les exclure de l'index courant ne les ferait pas disparaître d'un push qui conserve cet historique. Il faut soit établir les droits suffisants, soit autoriser un dépôt de publication distinct à partir d'une sélection propre, en conservant intact l'historique local original. Aucune réécriture d'historique, aucun commit ni push n'a lieu pendant cette préparation.

GitHub CLI n'est pas disponible dans le terminal audité. La connexion intégrée identifie `MohcineBoutahiri`. La recherche et la consultation de `WebCognitive-Engine` n'ont pas trouvé de dépôt accessible ; une réponse 404 ne prouve pas son absence hors du périmètre d'accès. Une nouvelle vérification sera nécessaire avant création après autorisation.

## Complément de livraison autorisée

La décision d'historique est résolue : copie de publication séparée avec nouvel historique et original intact. La sélection finale comporte 151 fichiers, après exclusion du générateur dépendant du module documentaire contenant des références personnelles. L'import isolé réussit ; la génération isolée échoue faute du fichier historique `reports/final_report_20261128/verified_facts.json`. Aucun rapport n'est remplacé. Les résultats des 89 tests ci-dessus restent ceux de la préparation, sans nouvelle campagne globale annoncée.

## Vérification supplémentaire de la copie sans données

La reprise des mêmes 89 cas dans la copie de publication sans corpus donne **87 réussites et 2 échecs en 5,07 secondes**. Les deux échecs sont `test_real_artifacts_read_only_and_consistent` et `test_export_matches_filtered_document_values`, faute de JSON documentaires. Aucun résultat initial n'est remplacé : les 89 réussites de préparation correspondent au projet disposant des artefacts. Le README fournit une sélection reproductible excluant explicitement ces deux cas.

Le contrôle Git des espaces relève uniquement deux lignes blanches avec espaces déjà présentes dans `frontend/ui_components.py` (29 et 73). Elles sont conservées pour ne pas modifier le code. Les fins de ligne Windows sont prises en compte par le paramètre Git local `cr-at-eol`.

La commande sans données fournie dans le README a ensuite réussi : **87 passed, 2 deselected en 4,49 secondes**. Les deux exclusions sont explicites et ne modifient aucun test.
