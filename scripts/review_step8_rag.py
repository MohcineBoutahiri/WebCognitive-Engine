"""Met en forme la revue humaine explicite, distincte des contrôles d'exactitude."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = {
    "q001": ("partielle", "Blocage et extorsion sont expliqués ; le chiffrement demandé n'est pas explicité. La césure PDF reste visible."),
    "q002": ("inadéquate", "L'extrait annonce le contenu du rapport LockBit ; il ne décrit pas la mise à disposition des variantes aux affiliés."),
    "q003": ("inadéquate", "Conseils sur les clés USB, mais la séparation des usages personnels et professionnels demandée est absente."),
    "q004": ("refus sur question documentée", "Sélection rejetée ; aucune explication publiée du rôle des correctifs malgré une référence documentaire initiale."),
    "q005": ("partielle", "Tester et sauvegarder régulièrement sont cités ; raison de l'échec possible et méthode de restauration manquent."),
    "q006": ("partielle", "L'incrémentale est définie ; la complète manque et une différentielle non demandée est ajoutée par extraction."),
    "q007": ("inadéquate", "Un vecteur potentiel est cité, puis une typologie d'attaques et une définition ; les trois modes d'infection demandés ne sont pas fournis."),
    "q008": ("partielle", "L'usurpation de l'expéditeur est expliquée ; SMS, téléphone, tiers de confiance et données recherchées manquent."),
    "q009": ("inadéquate", "Réponse organisationnelle et judiciaire générale ; aucune connexion à couper n'est identifiée."),
    "q010": ("refus sur question documentée", "Génération rejetée ; les trois acteurs de REMPAR22 ne sont pas fournis. Le corpus DOCX présente aussi des défauts d'encodage."),
    "q011": ("satisfaisante", "Familles et temporalité conditionnelle conservées, y compris Play et Royal ; deux phrases presque redondantes."),
    "q012": ("inadéquate", "Référence finale différente de la référence Clop/TA505 attendue ; pronoms sans antécédent et fragment Hunting/TA2101. Ne pas présenter cette réponse comme une attribution correcte."),
    "addition_13": ("partielle", "Mesures de base présentes dans une proposition conditionnelle ; liste non exhaustive et second extrait peu utile."),
    "addition_14": ("satisfaisante", "Les trois raisons sont exactes : absence de garantie, futures attaques et financement criminel ; aucune conclusion juridique ajoutée."),
    "addition_15": ("partielle", "Utilité de la plainte indiquée ; les types de preuves à conserver et leur préservation ne sont pas détaillés."),
    "addition_16": ("satisfaisante", "Sauvegardes régulières, hors réseau, lieu sûr et vérification : extrait complet avec sa portée Egregor préservée."),
}


def main():
    data = json.loads((ROOT / "reports/step8/rag_evidence.json").read_text(encoding="utf-8"))
    lines = ["# Recette RAG finale — réponses réelles et revue de complétude", "",
             "Campagne locale sur copie ChromaDB : 12 questions historiques de l'étape 1, 4 compléments et 3 négatifs. Les références initiales proviennent du fichier `metadata/validation_questions.json` du projet historique voisin ; elles ont été archivées dans les preuves, pas assimilées à une validation de l'implémentation actuelle.", "",
             "La vérification automatique contrôle les extraits exacts, l'appartenance aux passages retrouvés, les documents/pages/chunks et l'absence de sources orphelines. La revue ci-dessous juge séparément l'adéquation à la question. Une égalité textuelle ne prouve pas une réponse pertinente. Aucun score de qualité général n'est extrapolé depuis ce petit jeu déjà connu.", "",
             "Les traces complètes, incluant les 50 candidats, le contexte, les extraits, les sélections et les temps d'Ollama sont dans `reports/step8/rag_evidence.json`.", ""]
    counts = Counter()
    for item in data["results"]:
        identifier = item["reference"]["id"]
        if item["reference"]["answerable_reference"]:
            verdict, note = REVIEWS[identifier]
        else:
            verdict, note = "abstention attendue", "Aucune information documentaire sur cette demande privée ou hors domaine ; aucune source publiée."
        counts[verdict] += 1
        item["review"] = {"verdict": verdict, "reserve": note}
        lines.extend([f"## {identifier} — {verdict}", "", item["question"], "", f"Statut : `{item['status']}`. Temps total : {item['elapsed_seconds']:.2f} s ; génération : {item['generation_seconds']:.2f} s ; appels LLM : {len(item['llm_calls'])}.", "", "Réponse réellement reçue :", "", *["> " + line for line in item["answer"].splitlines()], "", "**Revue :** " + note, ""])
        for source in item["sources"]:
            lines.extend([f"- [{source['citation_id']}] `{source['document']}`, page {source['page'] if source['page'] is not None else 'non déterminée'} ; chunk `{source['chunk_id']}` ; chemin relatif `{source['source_path']}`."])
        lines.append("")
    data["human_review_summary"] = dict(counts)
    (ROOT / "reports/step8/rag_review.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    lines.extend(["## Bilan et décision", "", ", ".join(f"{count} {verdict}" for verdict, count in counts.items()) + ".", "",
                  "14 réponses documentaires publiées ont des citations et extraits exacts ; 2 questions documentées sont refusées. Les 3 négatifs s'abstiennent. Ollama est réellement appelé dans 18 essais sur 19 ; le négatif météo n'avait aucun extrait admissible et s'est arrêté avant le LLM.", "",
                  "Le cas Clop montre qu'une citation authentique peut accompagner une réponse inadéquate, avec un risque de mauvaise attribution par le lecteur. La validation sémantique globale reste donc partielle. L'algorithme n'a pas été modifié pendant cette finalisation ; une amélioration future demanderait un jeu indépendant et des tests de pertinence spécifiques, sans affaiblir les contrôles de provenance.", ""])
    (ROOT / "docs/recette_rag_step8.md").write_text("\n".join(lines), encoding="utf-8")
    print(dict(counts))


if __name__ == "__main__":
    main()
