"""Dernière recette de mise en page, sans nouvel appel RAG ni données simulées."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/ui_ux_20261116"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    capture.OUT = ROOT / "docs/ui_ux_assets"
    b = capture.Browser(args.profile)
    report = {"date": datetime.now().astimezone().isoformat(), "captures": [], "layouts": []}

    def viewport(w, h):
        b.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(.5)

    def click(label, selector="button"):
        b.js("[...document.querySelectorAll(" + json.dumps(selector) + ")].find(e=>e.innerText.includes(" + json.dumps(label) + ")).click()")

    def top():
        b.js("document.querySelector('.stMain').scrollTo({top:0,behavior:'instant'})")

    def shot(name):
        b.js("document.querySelectorAll('[data-testid=stSidebar], [data-testid=stSidebar] *').forEach(e=>{if(e.scrollTop)e.scrollTop=0})")
        time.sleep(.4)
        b.screenshot(name + ".png")
        report["captures"].append(name + ".png")

    def dimensions(page):
        value = b.js("({width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,mainClient:document.querySelector('.stMain').clientWidth,mainScroll:document.querySelector('.stMain').scrollWidth})")
        value["page"] = page
        assert value["documentWidth"] <= value["width"]
        assert value["mainScroll"] <= value["mainClient"]
        report["layouts"].append(value)

    try:
        viewport(1440, 1000)
        click("Dashboard Dataviz", "label")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8")
        # Le rerun relit le fichier CSS local de la version finale.
        click("Actualiser les analyses")
        time.sleep(2)
        top()
        shot("06_dashboard_filtres")
        click("Corpus", "[role=tab]")
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'start',behavior:'instant'})")
        shot("07_dashboard_kpi_vue_ensemble")
        for tab, name in [("Passages", "08_passages"), ("Mots-clés", "09_mots_cles"), ("Comparaison", "10_comparaison")]:
            click(tab, "[role=tab]")
            b.js("document.querySelector('[role=tablist]').scrollIntoView({block:'start',behavior:'instant'})")
            shot(name)
        b.js("[...document.querySelectorAll('h3')].find(e=>e.innerText.includes('Exporter les analyses')).scrollIntoView({block:'start',behavior:'instant'})")
        shot("11_exports_csv")
        click("Corpus", "[role=tab]")
        for w, h in [(1366, 768), (768, 1024), (375, 812), (812, 375)]:
            viewport(w, h)
            top()
            dimensions("dashboard")
            shot(f"dashboard_{w}x{h}")
        viewport(375, 812)
        # Vérifier le repli natif, y compris la disponibilité de tous les outils.
        click("keyboard_double_arrow_right")
        shot("sidebar_mobile_ouverte")
        report["mobile_sidebar_expanded"] = b.js("document.querySelector('[data-testid=stSidebar]').getAttribute('aria-expanded')")
        click("keyboard_double_arrow_left")
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'start',behavior:'instant'})")
        shot("dashboard_mobile_kpi")
        b.js("document.querySelector('[role=tablist]').scrollIntoView({block:'start',behavior:'instant'})")
        shot("dashboard_mobile_graphiques")
        viewport(1440, 1000)
        # Le menu reste utilisable après repli manuel sur mobile.
        expanded = b.js("document.querySelector('[data-testid=stSidebar]').getAttribute('aria-expanded')")
        if expanded == "false":
            click("keyboard_double_arrow_right")
        click("Assistant IA", "label")
        b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length===4")
        b.js("document.querySelectorAll('[data-testid=stChatMessage]')[1].scrollIntoView({block:'center',behavior:'instant'})")
        shot("03_reponse_citations")
        b.js("(()=>{const e=document.querySelector('[data-testid=stChatMessage] details');if(!e.open)e.querySelector('summary').click();e.scrollIntoView({block:'center',behavior:'instant'})})()")
        shot("04_source_pdf_ouverte")
        click("Nouvelle conversation")
        b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length===0")
        report["reset_conversation"] = True
        top()
        shot("01_assistant_accueil")
        for w, h in [(1366, 768), (768, 1024), (375, 812), (812, 375)]:
            viewport(w, h)
            top()
            dimensions("assistant")
            shot(f"responsive_{w}x{h}")
        viewport(1440, 1000)
        # Focus clavier réel : entrer dans la navigation, puis tabuler.
        b.js("document.querySelector('input[type=radio]').focus()")
        focuses = []
        for _ in range(10):
            for kind in ["keyDown", "keyUp"]:
                b.call("Input.dispatchKeyEvent", {"type": kind, "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
            focuses.append(b.js("(()=>{let e=document.activeElement;return {tag:e.tagName,label:e.getAttribute('aria-label')||e.innerText,outline:getComputedStyle(e).outlineStyle,shadow:getComputedStyle(e).boxShadow}})()"))
        report["keyboard"] = focuses
        assert any(f["tag"] == "BUTTON" and f["outline"] == "solid" for f in focuses)
        report["success"] = True
    finally:
        (OUT / "layout_final.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        b.ws.close()
    print(json.dumps({"success": report["success"], "captures": len(report["captures"])}))


if __name__ == "__main__":
    main()
