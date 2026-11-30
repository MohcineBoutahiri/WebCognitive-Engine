"""Contrôle HTTP réel de la démonstration isolée, sans appel administratif."""
import hashlib
import json
from pathlib import Path
import sys
import httpx

ROOT = Path(__file__).resolve().parents[1]


def fingerprints() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / "data").rglob("*") if p.is_file()}


def main() -> None:
    # Cette URL correspond au serveur de validation lancé avec --db sur une copie.
    before = fingerprints()
    result: dict = {"base_url": "http://127.0.0.1:8770", "production_index_called": False, "checks": {}}
    with httpx.Client(base_url=result["base_url"], trust_env=False, timeout=240) as client:
        for path in ("/health", "/stats", "/analytics"):
            response = client.get(path)
            assert response.status_code == 200
            result["checks"][path] = response.json()
        analytics = result["checks"]["/analytics"]
        assert analytics["summary"]["chunks"] == result["checks"]["/stats"]["vectors"] == 2768
        selected = client.get("/analytics", params={"formats": "PDF", "keyword": "sauvegarde", "top_n": 10})
        assert selected.status_code == 200 and selected.json()["summary"]["documents"] == 12
        result["checks"]["pdf_filter"] = selected.json()["summary"]
        assert client.get("/analytics", params={"formats": "EXE"}).status_code == 422
        assert client.get("/analytics", params={"formats": ""}).json()["summary"]["documents"] == 0
        search = client.post("/search", json={"query": "Comment protéger les sauvegardes contre les rançongiciels ?", "top_k": 5})
        assert search.status_code == 200 and search.json()["total_results"] == 5
        result["checks"]["/search"] = {"http_status": search.status_code, "total_results": search.json()["total_results"]}
        reply = client.post("/ask", json={"question": "Pourquoi le paiement d'une rançon est-il déconseillé ?", "top_k": 5})
        assert reply.status_code == 200
        answer = reply.json()
        assert answer["status"] == "answered" and "ne garantit pas la récupération" in answer["answer"]
        assert "finance directement les cybercriminels" in answer["answer"]
        for source in answer["sources"]:
            assert f"[{source['citation_id']}]" in answer["answer"]
        result["checks"]["/ask"] = answer
    after = fingerprints()
    result["protected_data_files"] = len(before)
    result["changed_data_files"] = sorted(name for name in before if before[name] != after.get(name))
    assert before == after
    result["success"] = True
    (ROOT / "reports/step7/http_validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HTTP : health, stats, analytics, filtres, search et ask réussis ; données inchangées.")


if __name__ == "__main__":
    main()
