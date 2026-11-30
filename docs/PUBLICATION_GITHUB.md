# Publication GitHub — WebCognitive Engine

## Périmètre autorisé

Compte : `MohcineBoutahiri`. Dépôt cible : `WebCognitive-Engine`. Visibilité : **privée**. Branche de publication : `main`. L'utilisateur a explicitement autorisé la création, le commit initial et le push après contrôle. Ce document décrit la sélection préparée ; la confirmation du serveur et le hash sont fournis dans le bilan de livraison après le push.

Un nouveau dépôt Git est initialisé dans une copie séparée. Aucun commit du dépôt original n'est importé : son ancien commit contenant trente documents tiers reste exclusivement dans le dépôt original, conservé intact. Aucun force push, changement d'ACL, accès à ChromaDB ou recalcul d'embeddings n'est effectué.

## Sélection finale

La [liste exhaustive](publication_assets/fichiers_a_publier.txt) contient **151 fichiers** : code `src`, interface `frontend`, tests, scripts, dépendances, configuration, documentations, copies PDF préparées et six captures authentiques extraites du rapport. Les [catégories](publication_assets/selection_fichiers.csv) explicitent les exclusions. Le corpus, `data/`, ChromaDB, embeddings, modèles, environnements, caches et secrets sont exclus. L'[inventaire documentaire](publication_assets/inventaire_sources.csv) ne contient que des métadonnées et empreintes ; les droits de redistribution des documents ne sont pas établis.

Le module `report_final_content.py` contient des références personnelles locales. Selon la solution de repli expressément autorisée, il reste exclu et le générateur qui l'importe, `build_university_final_report.py`, est également exclu. La sélection initiale de 152 fichiers devient donc 151. Le PDF final demeure dans `docs/publication/rapport-WebCognitive.pdf`.

## Contrôles et limites

Les 152 empreintes initiales ont été vérifiées avant la copie. Seuls les documents de livraison et leurs inventaires sont actualisés dans la copie ; aucun code métier n'est modifié. L'import isolé du générateur avec ses deux modules réussit. La génération isolée échoue sur `reports/final_report_20261128/verified_facts.json` absent ; aucune génération complète ou export PDF nouveau n'est annoncé. Les fichiers originaux restent inchangés. Les autres générateurs et exporteurs historiques nécessitent éventuellement des artefacts privés non fournis.

Les **332 tests réussis** appartiennent à la dernière campagne historique documentée. Les **89 tests ciblés de préparation** ont réellement réussi et sont détaillés dans [VALIDATION_PUBLICATION.md](VALIDATION_PUBLICATION.md) ; ils ne remplacent pas une campagne globale. L'installation neuve complète n'est pas validée. Les données et modèles doivent être préparés séparément selon [INSTALLATION_DONNEES.md](INSTALLATION_DONNEES.md).

Aucune licence open source n'est ajoutée. Aucun fichier n'approche 50 MiB ; Git LFS n'est pas utilisé. Les PDF et captures proviennent des copies préparées et contrôlées lors de l'audit ; leur provenance est conservée.

## Consultation et accès enseignant

Le README présente l'architecture, les huit étapes, les résultats et les commandes locales. Le lien GitHub donne accès au code et aux documents, sans déployer l'application.

Après publication, ouvrir les paramètres du dépôt GitHub, puis **Collaborators**, **Add people** et sélectionner le compte GitHub du professeur. Celui-ci devra accepter l'invitation. Aucune invitation n'est envoyée automatiquement. Garder la visibilité privée.
