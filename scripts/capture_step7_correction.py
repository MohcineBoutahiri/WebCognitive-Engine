"""Recette navigateur réelle de la correction, sur les services de démonstration isolés."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time
import httpx
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/step7/final_correction"
OUTPUT = ROOT / "docs/step7_assets/final_correction"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    OUTPUT.mkdir(exist_ok=True)
    capture.OUT = OUTPUT
    b = capture.Browser(args.profile)
    report = {"captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "browser_driver_account": subprocess.check_output(["whoami"], text=True).strip(),
              "frontend_url": "http://127.0.0.1:8504", "backend_url": "http://127.0.0.1:8771",
              "captures": [], "checks": {}, "production_index_called": False}

    def click(selector: str, label: str) -> None:
        assert b.js("(()=>{const e=[...document.querySelectorAll("+json.dumps(selector)+")].find(e=>e.innerText.trim()==="+json.dumps(label)+");if(!e)return false;e.click();return true})()"), label

    def save(name: str, title: str, selector: str | None = None) -> None:
        if selector:
            b.js("document.querySelector("+json.dumps(selector)+").scrollIntoView({block:'center',behavior:'instant'})")
        time.sleep(.8)
        b.screenshot(name)
        report["captures"].append({"file": name, "title": title})

    def type_in(selector: str, value: str) -> None:
        assert b.js("(()=>{const e=document.querySelector("+json.dumps(selector)+");if(!e)return false;e.scrollIntoView({block:'center',behavior:'instant'});e.focus();return true})()")
        b.call("Input.insertText", {"text": value})

    try:
        b.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1.5, "mobile": False})
        b.call("Page.navigate", {"url": report["frontend_url"]})
        b.wait("document.body && document.body.innerText.includes('Assistant IA')")
        click("label", "Dashboard Dataviz")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8", timeout=60)
        report["checks"]["eight_real_charts"] = True
        save("dashboard.png", "Dashboard corrigé, état complet")
        save("kpis.png", "KPI réels : documents et chunks", ".st-key-analytics_kpis")
        names = [("formats", "Formats"), ("volumes_formats", "Volumes par format"), ("top10", "Top 10 des volumes documentaires"),
                 ("chunks", "Statistiques et distribution des chunks"), ("chunks_documents", "Chunks par document"),
                 ("mots_cles", "Mots-clés sans filtre"), ("comparaison_lexicale", "Occurrences par document"),
                 ("configurations", "Trois configurations historiques vérifiées")]
        for index, (name, title) in enumerate(names):
            b.js("document.querySelectorAll('[data-testid=stPlotlyChart]')["+str(index)+"].setAttribute('data-correction-capture','current')")
            save(name+".png", title, '[data-correction-capture="current"]')
            b.js("document.querySelector('[data-correction-capture=current]').removeAttribute('data-correction-capture')")
        for name in ("HTML", "DOCX", "TXT"):
            assert b.js("(()=>{const e=document.querySelector('[data-testid=stMultiSelect] button[aria-label=\"Remove "+name+"\"]');if(!e)return false;e.click();return true})()")
            time.sleep(.15)
        click("button", "Appliquer les filtres")
        b.wait("document.body.innerText.includes('Sélection : 12 documents')", timeout=30)
        report["checks"]["pdf_filter"] = True
        save("filtre_pdf.png", "Filtre PDF : 12 documents et leurs chunks")
        with httpx.Client(trust_env=False, timeout=30) as c:
            pdf = c.get(report["backend_url"]+"/analytics", params={"formats": "PDF", "keyword": "sauvegarde"}).json()
            target = pdf["keyword_documents"][0]
        # Choisir un document réellement présent dans les résultats filtrés.
        selector = '[data-testid="stMultiSelect"]:nth-of-type(2) input'
        b.js("document.querySelectorAll('[data-testid=stMultiSelect] input')[1].setAttribute('data-correction-input','document')")
        type_in('[data-correction-input="document"]', target["document"])
        b.wait("!!document.querySelector('[role=option]')", timeout=15)
        click('[role="option"]', target["document"])
        click("button", "Appliquer les filtres")
        b.wait("document.body.innerText.includes('Sélection : 1 documents')", timeout=30)
        report["checks"]["document_filter"] = target["document"]
        save("filtre_document.png", "Sélection d'un document réel")
        click("button", "Réinitialiser les filtres")
        b.wait("document.body.innerText.includes('Sélection : 30 documents') && document.querySelector('[data-testid=stTextInput] input').value===''", timeout=30)
        type_in('[data-testid="stTextInput"] input', "sauvegarde")
        click("button", "Appliquer les filtres")
        b.wait("document.body.innerText.includes('Filtre lexical actif : sauvegarde')", timeout=30)
        report["checks"]["keyword_filter"] = True
        save("filtre_lexical.png", "Filtre sauvegarde explicite")
        click("button", "Réinitialiser les filtres")
        b.wait("document.querySelector('[data-testid=stTextInput] input').value===''", timeout=30)
        type_in('[data-testid="stTextInput"] input', "termeinexistantxyz")
        click("button", "Appliquer les filtres")
        b.wait("document.body.innerText.includes('Aucun terme ne correspond')", timeout=30)
        report["checks"]["normal_empty_lexical_result"] = True
        save("filtre_vide.png", "Résultat lexical vide normal et expliqué", '[data-testid="stAlert"]')
        click("button", "Réinitialiser les filtres")
        b.wait("document.querySelector('[data-testid=stTextInput] input').value==='' && document.querySelectorAll('[data-testid=stPlotlyChart]').length===8", timeout=30)
        report["checks"]["reset_filters"] = True
        click("label", "Assistant IA")
        b.wait("!!document.querySelector('textarea') && !document.querySelector('textarea').disabled", timeout=30)
        b.type_question("Pourquoi le paiement d'une rançon est-il déconseillé ?")
        b.send()
        b.wait("document.body.innerText.includes('ne garantit pas la récupération') && !document.querySelector('textarea').disabled", timeout=180)
        save("chat_rag.png", "Chat réel après correction, réponse et citation")
        click("label", "Dashboard Dataviz")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8", timeout=30)
        click("label", "Assistant IA")
        b.wait("document.body.innerText.includes('ne garantit pas la récupération')", timeout=30)
        report["checks"]["chat_response_and_history_preserved"] = True
        report["success"] = True
    finally:
        (REPORTS / "browser_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        b.ws.close()


if __name__ == "__main__":
    main()
