"""Captures natives et contrôles limités d'ergonomie sur les services locaux."""
from datetime import datetime
import json
from pathlib import Path
import time
import httpx
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/step8"


def main():
    capture.OUT = ROOT / "docs/step8_assets/screenshots"
    capture.OUT.mkdir(parents=True, exist_ok=True)
    profile = Path((OUT / "browser_profile.txt").read_text(encoding="utf-8-sig").strip())
    b = capture.Browser(profile)
    result = {"date": datetime.now().astimezone().isoformat(), "frontend": "http://127.0.0.1:8501", "api": "http://127.0.0.1:8000", "captures": []}
    def shot(name):
        time.sleep(.4)
        b.screenshot(name + ".png")
        result["captures"].append(name + ".png")
    try:
        b.call("Page.navigate", {"url": result["frontend"]})
        b.wait("document.body && document.body.innerText.includes('FastAPI connecté')")
        b.wait("!!document.querySelector('textarea') && !document.querySelector('textarea').disabled")
        shot("chat_accueil")
        # Vraies touches Tab, état du focus retourné par le navigateur.
        focused = []
        for _ in range(12):
            for kind in ("keyDown", "keyUp"):
                b.call("Input.dispatchKeyEvent", {"type": kind, "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
            focused.append(b.js("(()=>{const e=document.activeElement;return {tag:e.tagName,label:e.getAttribute('aria-label')||e.innerText?.slice(0,60)||'',outline:getComputedStyle(e).outlineStyle}})()"))
        result["keyboard_tab_focus"] = focused
        b.type_question("Pourquoi le paiement d'une rançon est-il déconseillé ?")
        b.send()
        b.wait("document.body.innerText.includes('ne garantit pas la récupération') && !document.querySelector('textarea').disabled")
        shot("chat_paiement")
        b.type_question("Comment protéger les sauvegardes contre les rançongiciels ?")
        b.send()
        b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length>=4 && document.body.innerText.includes('Page 9') && !document.querySelector('textarea').disabled")
        b.js("(()=>{const e=[...document.querySelectorAll('[data-testid=stExpander]')].find(e=>e.innerText.includes('Page 9'));if(e){e.querySelector('summary').click();e.scrollIntoView({block:'center',behavior:'instant'})}})()")
        shot("source_pdf")
        result["pdf_source_visible"] = b.js("document.body.innerText.includes('CERTFR-2020-CTI-012.pdf')")
        b.js("[...document.querySelectorAll('label')].find(e=>e.innerText.trim()==='Dashboard Dataviz').click()")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8")
        b.js("[...document.querySelectorAll('summary')].find(e=>e.innerText.includes('Version et actualisation')).click()")
        b.wait("document.body.innerText.includes('Version analytique : step7.3')")
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'center',behavior:'instant'})")
        shot("dashboard")
        result["eight_charts"] = True
        result["correct_api"] = b.js("document.body.innerText.includes('API utilisée : http://127.0.0.1:8000')")
        b.js("[...document.querySelectorAll('button')].find(e=>e.innerText.trim()==='Actualiser les analyses').click()")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8")
        b.wait("document.querySelectorAll('[data-testid=stDownloadButton]').length===8")
        result["exports_visible"] = b.js("document.querySelectorAll('[data-testid=stDownloadButton]').length")
        b.js("[...document.querySelectorAll('h3')].find(e=>e.innerText.includes('Exporter les analyses')).scrollIntoView({block:'start',behavior:'instant'})")
        shot("exports_csv")
        b.call("Emulation.setDeviceMetricsOverride", {"width": 430, "height": 900, "deviceScaleFactor": 1.5, "mobile": False})
        time.sleep(1)
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'center',behavior:'instant'})")
        shot("dashboard_mobile")
        result["narrow_viewport"] = b.js("({width:innerWidth,documentWidth:document.documentElement.scrollWidth})")
        result["success"] = result["correct_api"] and result["pdf_source_visible"]
        with httpx.Client(trust_env=False, timeout=10) as client:
            analytics = client.get(result["api"] + "/analytics").json()
        result["analytics_revision"] = analytics["analytics_revision"]
        result["warnings"] = analytics["warnings"]
        (OUT / "browser_validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        b.ws.close()


if __name__ == "__main__":
    main()
