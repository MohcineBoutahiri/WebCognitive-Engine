"""Capture du dashboard réellement servi, via le navigateur CDP local existant."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import httpx
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/step7_assets/screenshots"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    capture.OUT = OUTPUT
    browser = capture.Browser(args.profile)
    report = {"captured_at": datetime.now().isoformat(timespec="seconds"), "url": "http://127.0.0.1:8503",
              "captures": [], "checks": {}, "production_index_called": False}

    def click_text(selector: str, label: str) -> None:
        expression = "(()=>{const e=[...document.querySelectorAll("+json.dumps(selector)+")].find(e=>e.innerText.trim()==="+json.dumps(label)+");if(!e)return false;e.click();return true})()"
        assert browser.js(expression), f"Contrôle non trouvé : {label}"

    def save(name: str, title: str, selector: str | None = None) -> None:
        if selector:
            browser.js("document.querySelector(" + json.dumps(selector) + ").scrollIntoView({block:'center',behavior:'instant'})")
        time.sleep(.7)
        browser.screenshot(name)
        report["captures"].append({"file": name, "title": title, "selector": selector})

    try:
        browser.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1.5, "mobile": False})
        browser.call("Page.navigate", {"url": report["url"]})
        browser.wait("document.body && document.body.innerText.includes('Assistant IA')")
        click_text("label", "Dashboard Dataviz")
        browser.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length>=7", timeout=60)
        browser.wait("document.querySelectorAll('.js-plotly-plot .main-svg').length>=7", timeout=30)
        report["checks"]["seven_charts_rendered"] = True
        save("dashboard.png", "Vue générale du dashboard réel")
        save("kpis.png", "Indicateurs calculés du corpus", ".st-key-analytics_kpis")
        titles = [("formats", "Répartition des formats"), ("volumes", "Volumes textuels par format"),
                  ("distribution_chunks", "Histogramme des tailles des chunks"), ("chunks_documents", "Chunks par document"),
                  ("mots_cles", "Fréquences lexicales"), ("comparaison_lexicale", "Comparaison lexicale des documents"),
                  ("configurations", "Configurations historiques de chunking")]
        for index, (name, title) in enumerate(titles):
            # :nth-of-type n'est pas fiable à travers les conteneurs Streamlit.
            browser.js("document.querySelectorAll('[data-testid=stPlotlyChart]')["+str(index)+"].setAttribute('data-step7-capture','current')")
            save(name+".png", title, '[data-step7-capture="current"]')
            browser.js("document.querySelector('[data-step7-capture=current]').removeAttribute('data-step7-capture')")
        # Effacer la sélection de formats avec le contrôle natif.
        details = browser.js("[...document.querySelectorAll('[data-testid=stMultiSelect]')][0].outerHTML")
        (ROOT / "reports/step7/multiselect_dom.txt").write_text(details, encoding="utf-8")
        browser.js("(()=>{const e=document.querySelector('[data-testid=stMultiSelect] input');e.scrollIntoView({block:'center'});e.focus()})()")
        # Retirer trois tags par leur croix native, en conservant PDF.
        removed = 0
        for format_name in ("HTML", "DOCX", "TXT"):
            removed += bool(browser.js("(()=>{const e=document.querySelector('[data-testid=stMultiSelect] button[aria-label=\"Remove "+format_name+"\"]');if(!e)return false;e.click();return true})()"))
            time.sleep(.15)
        report["checks"]["format_tags_removed"] = removed
        browser.js("(()=>{const e=document.querySelector('[data-testid=stTextInput] input');e.scrollIntoView({block:'center'});e.focus()})()")
        browser.call("Input.insertText", {"text": "sauvegarde"})
        click_text("button", "Appliquer les filtres")
        browser.wait("document.body.innerText.includes('Sélection : 12 documents')", timeout=30)
        report["checks"]["pdf_filter_12_documents"] = True
        save("filtres.png", "Filtres réels : PDF et sauvegarde")
        click_text("button", "Réinitialiser les filtres")
        browser.wait("document.body.innerText.includes('Sélection : 30 documents')", timeout=30)
        browser.wait("document.querySelector('[data-testid=stTextInput] input').value===''", timeout=30)
        report["checks"]["reset_keyword_empty"] = True
        report["checks"]["reset_30_documents"] = True
        # Validation d'un petit écran : la barre latérale peut rester dépliée.
        browser.call("Emulation.setDeviceMetricsOverride", {"width": 430, "height": 932, "deviceScaleFactor": 1.5, "mobile": False})
        browser.js("document.querySelector('[data-testid=stMain]').scrollTo(0,0)")
        time.sleep(.7)
        save("mobile.png", "Dashboard dans une fenêtre étroite de 430 pixels")
        browser.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1050, "deviceScaleFactor": 1.5, "mobile": False})
        click_text("label", "Assistant IA")
        browser.wait("document.querySelector('textarea') && !document.querySelector('textarea').disabled", timeout=30)
        report["checks"]["return_chat_enabled"] = True
        save("retour_chat.png", "Retour à l'assistant existant")
        with httpx.Client(trust_env=False, timeout=30) as client:
            report["stats_copy"] = client.get("http://127.0.0.1:8770/stats").json()
            report["analytics_summary"] = client.get("http://127.0.0.1:8770/analytics").json()["summary"]
        report["success"] = True
    finally:
        (ROOT / "reports/step7/browser_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        browser.ws.close()


if __name__ == "__main__":
    main()
