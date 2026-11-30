"""Révision du rapport à partir des verdicts explicites et du XML final."""
from collections import Counter
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports/rag_quality_20261115"
LABELS=["Blocage et rançon","LockBit et affiliés RaaS","Usages personnels/professionnels","Correctifs de sécurité",
        "Pourquoi/comment tester les sauvegardes","Complète / incrémentale","Trois modes d'infection","Canaux du hameçonnage",
        "Connexions à couper","Pilotes REMPAR22","Familles FIN12","Clop / TA505 / octobre 2019",
        "Prévention de l'entreprise","Paiement des rançons","Conservation des preuves","Sauvegardes hors réseau"]


def main():
    comparison=json.loads((OUT/"comparison.json").read_text(encoding="utf-8"))
    suite=next(ET.parse(OUT/"final_pytest.xml").getroot().iter("testsuite"))
    assert suite.attrib["failures"]==suite.attrib["errors"]==suite.attrib["skipped"]=="0"
    count=int(suite.attrib["tests"]);seconds=float(suite.attrib["time"])
    counts=comparison["after"]
    summary=f"{counts['satisfaisante']} réponses satisfaisantes, {counts['partielle']} partielles, {counts['inadéquate']} inadéquates et {counts['refus sur question documentée']} refus sur 16 questions documentaires"
    source=(ROOT/"docs/rapport_final_webcognitive.md").read_text(encoding="utf-8")
    source=source.replace("Date de rédaction : 13 novembre 2026","Date de rédaction : 16 novembre 2026")
    source=source.replace("step8_assets/figures/","rag_quality_assets/figures/")
    source=source.replace("capture finale","capture de la recette initiale du 12 novembre").replace("capture de la recette finale","capture de la recette initiale du 12 novembre")
    source=source.replace("Dashboard actuel sur l'API 8000","Dashboard de la recette initiale sur l'API 8000")
    source=source.replace("Les captures sont authentiques.","Les captures d'interface sont des preuves authentiques de la recette initiale ; les réponses révisées sont conservées dans les nouvelles traces.")
    source=source.replace("Cependant, la recette finale montre que plusieurs réponses exactes textuellement restent incomplètes ou inadéquates à la question.","La recette initiale avait montré que des réponses exactes textuellement restaient incomplètes ou inadéquates. Une révision spécifique améliore les résultats, tout en laissant des réserves.")
    source=source.replace("Le service RAG examine 50 candidats, mélange les indices sémantiques et lexicaux et réduit les répétitions avant de construire un contexte de 6 000 caractères maximum.",
        "Le service RAG complète 50 voisins sémantiques par des candidats lexicaux et des chunks voisins déjà indexés, sans recalculer les vecteurs du corpus. Le contexte documentaire est borné à 12 000 caractères, métadonnées comprises ; huit unités sont présentées au LLM après présélection et déduplication.")
    chapter="""# 10. Recette documentaire révisée

## Une comparaison sur les mêmes références

La recette initiale comptait 3 réponses satisfaisantes, 6 partielles, 5 inadéquates et 2 refus. Les douze questions historiques et quatre compléments sont rejoués, avec les trois mêmes négatifs. Les références et critères sont conservés ; aucun résultat d'essai intermédiaire n'est choisi pour remplacer une ligne de la campagne finale.

La dernière campagne obtient SUMMARY. Les trois négatifs conservent une abstention sans citation. L'exactitude des citations est contrôlée séparément de la qualité sémantique.

![Revue de la dernière campagne complète ; les valeurs proviennent de la comparaison et non d'un score déduit des citations.](rag_quality_assets/figures/recette_rag.png){max-height=175}

Tableau — Résultats documentaires avant et après, sur seize questions identiques.
| Appréciation | Avant | Après |
|---|---:|---:|
| Satisfaisante | 3 | SAT |
| Partielle | 6 | PART |
| Inadéquate | 5 | BAD |
| Refus | 2 | REF |

Les décisions sont une revue explicite : une phrase exacte peut rester hors sujet, et une réponse avec tous les éléments utiles peut contenir des répétitions. Les réponses complètes, passages, temps et limites par cas sont conservés dans la comparaison détaillée.

""".replace("SUMMARY",summary).replace("SAT",str(counts["satisfaisante"])).replace("PART",str(counts["partielle"])).replace("BAD",str(counts["inadéquate"])).replace("REF",str(counts["refus sur question documentée"]))
    source=re.sub(r"# 10\. Recette documentaire finale.*?(?=<!-- page -->\n# 11\.)",lambda m:chapter,source,flags=re.S)
    source=source.replace("Aucune modification opportuniste du RAG n'a été faite pendant cette phase documentaire ; les cas sont conservés dans la revue détaillée.","Ces cas ont ensuite motivé la révision de récupération et de sélection décrite en annexe ; les résultats initiaux sont conservés.")
    source=source.replace("La dernière campagne collecte et réussit 294 tests, sans échec, erreur ou test ignoré, en 246,95 secondes. Les effectifs par étape sont 26, 35, 64, 41, 52, 68 et 8 pour les étapes 2 à 8.",
        f"La dernière campagne collecte et réussit {count} tests, sans échec, erreur ou test ignoré, en {seconds:.2f} secondes. Elle inclut les régressions de la révision RAG, les modèles réels et les bases isolées.")
    source=source.replace("Les 74 fichiers de données et 375 références hors journaux actifs restent identiques. Quatre journaux des services déjà lancés ont reçu des lignes : leur préfixe initial exact est vérifié par SHA-256. Ce sont des ajouts, pas des remplacements de rapports.",
        "Les 74 fichiers de données sont de nouveau comparés à leurs empreintes avant cette révision : aucun changement. Les anciennes réponses, évaluations et PDF sont conservés. Les journaux de la nouvelle recette sont séparés des preuves initiales.")
    source=source.replace("3 réponses satisfaisantes, 6 partielles, 5 inadéquates et 2 refus sur les 16 questions documentaires de la recette",summary)
    source=source.replace("reports/step8/release_pytest.xml","reports/rag_quality_20261115/final_pytest.xml")
    source=source.replace("reports/step8/rag_evidence.json","reports/rag_quality_20261115/final_rag/rag_evidence.json")
    source=source.replace("reports/step8/rag_review.json","reports/rag_quality_20261115/review.json")
    source=source.replace("reports/step8/integrity_after.json","reports/rag_quality_20261115/integrity.json")
    source=source.replace("scripts/generate_final_report.py","scripts/generate_rag_quality_report.py")
    source += "\n<!-- page -->\n# 21. Révision de qualité — méthode et réserves\n\n"
    source += "La récupération hybride et le voisinage corrigent des passages absents ou tronqués. Les listes et abréviations sont conservées par offsets exacts ; le contexte est présélectionné avant un choix structuré limité aux IDs réellement disponibles. Les demandes de conseils privilégient des instructions concrètes rattachées à leur document. Le prompt de sélection est en anglais ; les réponses restent les extraits français d'origine.\n\n"
    source += "Les essais intermédiaires sont archivés, y compris les régressions sur le paiement et la prévention. Une justification libre expérimentée n'a pas été retenue. Les références ne sont jamais utilisées par le code de recherche ou de sélection. Les mêmes critères de revue sont appliqués à la seule campagne finale complète.\n\n"
    source += "Les améliorations sont ajustées sur ce jeu connu : aucun jeu indépendant ni ablation ne permet de généraliser le gain. Une règle conservatrice refuse les demandes factuelles personnelles absentes du corpus ; elle peut entraîner un faux refus pour certaines formulations personnelles. L'héritage du sujet depuis un nom de document est un signal heuristique, pas une garantie de pertinence.\n\n"
    source += "La présence de toutes les informations attendues n'élimine pas les extraits supplémentaires, les répétitions ou le bruit d'extraction. Les questions de hameçonnage, de prévention et de conservation des preuves doivent rester appréciées selon leur revue effective, sans déclaration artificielle d'exhaustivité.\n"
    for start in (0,8):
        source += "\n<!-- page -->\n"+("# 22. Comparaison des seize questions" if start==0 else "## Comparaison — suite")+"\n\n"
        source += "Tableau — Revue sur les mêmes questions, sans changement des références.\n| Question | Avant | Après |\n|---|---|---|\n"
        for i,row in enumerate(comparison["rows"][start:start+8],start):
            source += f"| {i+1}. {LABELS[i]} | {row['before']} | {row['after']} |\n"
        source += "\nLes formulations intégrales, les sources et les limites de chaque réponse figurent dans docs/comparaison_qualite_rag.md. Les traces complètes sont conservées dans le dossier de preuves de cette révision.\n"
    (ROOT/"docs/rapport_final_webcognitive_qualite_rag.md").write_text(source,encoding="utf-8")
    print(summary)


if __name__=="__main__":
    main()
