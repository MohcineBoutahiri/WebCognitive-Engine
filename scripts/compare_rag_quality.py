"""Compare une campagne entière au témoin figé, avec revue manuelle séparée."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.validate_step5_answers import check_answer

OUT = ROOT / "reports/rag_quality_20261115"


def main():
    before = json.loads((OUT / "initial_rag_review.json").read_text(encoding="utf-8"))
    after = json.loads((OUT / "final_rag/rag_evidence.json").read_text(encoding="utf-8"))
    reviews = json.loads((OUT / "manual_review.json").read_text(encoding="utf-8"))
    assert len(before["results"])==len(after["results"])==19
    rows = []
    for old,new in zip(before["results"],after["results"]):
        assert old["reference"] == new["reference"], "Référence ou question modifiée"
        assert "error" not in new,new.get("error")
        check_answer(new,new["trace"]["retrieved"])
        identifier = new["reference"]["id"]
        review = reviews[identifier]
        new["review"] = review
        rows.append({"id":identifier,"question":new["question"],"before":old["review"]["verdict"],"after":review["verdict"],
                     "before_status":old["status"],"after_status":new["status"],"comment":review["reserve"],
                     "before_seconds":old["elapsed_seconds"],"after_seconds":new["elapsed_seconds"],
                     "citation_check":True,"llm_calls":len(new["llm_calls"])})
    categories=("satisfaisante","partielle","inadéquate","refus sur question documentée","abstention attendue")
    counts = Counter(row["after"] for row in rows)
    after["human_review_summary"] = {name:counts[name] for name in categories}
    (OUT / "review.json").write_text(json.dumps(after,ensure_ascii=False,indent=2),encoding="utf-8")
    comparison={"rows":rows,"before":dict(Counter(row["before"] for row in rows)),"after":after["human_review_summary"],
                "same_questions_and_references":True,"single_after_campaign":"final_rag/rag_evidence.json"}
    (OUT / "comparison.json").write_text(json.dumps(comparison,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# Comparaison qualité RAG — mêmes questions et références", "",
           "Révision des 15–16 novembre 2026. Une seule campagne finale complète est comparée au témoin initial. Les références, questions et critères ne sont pas changés. Les verdicts sont une revue humaine explicite, pas un score automatique déduit de la présence d'une citation.", "",
           "| Question | Avant | Après | Réserve / résultat |", "|---|---|---|---|"]
    for row in rows[:16]:
        lines.append(f"| {row['id']} — {row['question']} | {row['before']} | {row['after']} | {row['comment']} |")
    lines.extend(["", "## Totaux de cette comparaison", "", "Avant : " + json.dumps(comparison["before"],ensure_ascii=False) + ".", "",
                  "Après : " + json.dumps(comparison["after"],ensure_ascii=False) + ".", "",
                  "Les trois négatifs sont détaillés ci-dessous. L'exactitude des extraits et de leur provenance est contrôlée séparément de la complétude. Le diagnostic par cause est dans `diagnostic_qualite_rag.md`.", ""])
    for row,new in zip(rows,after["results"]):
        lines.extend([f"## {row['id']} — {row['question']}", "", f"Avant : {row['before']} ; après : **{row['after']}**. Statut : `{new['status']}`.", "",
                      f"Temps total : {new['elapsed_seconds']:.2f} s ; génération : {new['generation_seconds']:.2f} s ; appels Ollama : {len(new['llm_calls'])}.", "",
                      "Réponse réellement obtenue :", "", *["> "+line for line in new["answer"].splitlines()], "", "Revue : " + row["comment"], ""])
        for source in new["sources"]:
            lines.append(f"- [{source['citation_id']}] `{source['document']}`, page {source['page'] if source['page'] is not None else 'non déterminée'} ; chunk `{source['chunk_id']}` ; source relative `{source['source_path']}`.")
        if new["trace"].get("abstention_reason"):
            lines.append("Motif explicite : `"+new["trace"]["abstention_reason"]+"`.")
        lines.append("")
    lines.extend(["## Reproduction et limites", "",
                  "La copie Chroma et les 19 traces complètes sont dans `reports/rag_quality_20261115/final_rag`. Les essais intermédiaires sont conservés et ne sont pas combinés. Les temps des campagnes peuvent dépendre du chargement et de tests concurrents ; aucune accélération générale n'est revendiquée.", "",
                  "Les corrections ont été ajustées sur ce jeu connu, sans jeu indépendant ni comparaison par ablation. Le résultat ne garantit ni complétude sur une nouvelle question ni absence de contresens. La règle de refus sur les faits personnels est volontairement conservatrice et peut nécessiter une reformulation pour une question générale formulée personnellement.", ""])
    (ROOT / "docs/comparaison_qualite_rag.md").write_text("\n".join(lines),encoding="utf-8")
    print(json.dumps(comparison["after"],ensure_ascii=False))


if __name__ == "__main__":
    main()
