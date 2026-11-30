"""Recette visuelle réelle sur 8000/8501, avec le profil Chrome de test existant.

Aucun index ni document n'est modifié. Les sorties sont dans un dossier dédié.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import sys
import httpx
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "reports/ui_ux_20261116"
SHOTS = ROOT / "docs/ui_ux_assets"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--phase", choices=["chat", "dashboard", "responsive"], required=True)
    args = parser.parse_args()
    SHOTS.mkdir(exist_ok=True)
    capture.OUT = SHOTS
    b = capture.Browser(args.profile)
    result = {"date": datetime.now().astimezone().isoformat(), "phase": args.phase, "captures": []}

    def checkpoint():
        (OUT / f"browser_{args.phase}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    def shot(name):
        b.js("document.querySelectorAll('[data-testid=stSidebar], [data-testid=stSidebar] *').forEach(e=>{if(e.scrollTop)e.scrollTop=0})")
        time.sleep(.4)
        b.screenshot(name + ".png")
        result["captures"].append(name + ".png")
        checkpoint()

    def click(label, selector="button"):
        expr = "[...document.querySelectorAll(" + json.dumps(selector) + ")].find(e=>e.innerText.includes(" + json.dumps(label) + "))"
        assert b.js(f"!!({expr})"), label
        b.js(f"({expr}).click()")

    def top():
        b.js("document.querySelector('.stMain').scrollTo({top:0,behavior:'instant'})")

    def desktop():
        b.call("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

    try:
        desktop()
        b.wait("document.body && !!document.querySelector('[data-testid=stSidebar]')", timeout=30)
        if args.phase == "chat":
            b.wait("!!document.querySelector('textarea') && !document.querySelector('textarea').disabled")
            top()
            shot("01_assistant_accueil")
            # Le bouton suggéré envoie une vraie question au moteur local.
            click("Protéger les sauvegardes")
            time.sleep(.5)
            result["loading_disabled_input"] = b.js("!!document.querySelector('textarea')?.disabled")
            shot("02_generation_en_cours")
            b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length>=2 && !document.querySelector('textarea').disabled", timeout=240)
            result["conversation"] = b.js("[...document.querySelectorAll('[data-testid=stChatMessage]')].map(e=>e.innerText)")
            assert "[S" in result["conversation"][-1]
            shot("03_reponse_citations")
            expanders = b.js("[...document.querySelectorAll('[data-testid=stChatMessage] summary')].map(e=>e.innerText)")
            result["source_labels"] = expanders
            assert any("PDF" in label and "Page" in label for label in expanders)
            b.js("[...document.querySelectorAll('[data-testid=stChatMessage] summary')].find(e=>e.innerText.includes('PDF')).click()")
            b.js("[...document.querySelectorAll('[data-testid=stChatMessage] summary')].find(e=>e.innerText.includes('PDF')).scrollIntoView({block:'start',behavior:'instant'})")
            shot("04_source_pdf_ouverte")
            result["source_texts"] = b.js("[...document.querySelectorAll('[data-testid=stChatMessage] pre')].map(e=>e.innerText)")
            assert result["source_texts"]
            # Contrôle hors corpus dans la même session.
            b.type_question("Quelle météo fera-t-il demain à Tokyo ?")
            b.send()
            b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length>=4 && !document.querySelector('textarea').disabled", timeout=240)
            result["abstention"] = b.js("[...document.querySelectorAll('[data-testid=stChatMessage]')].at(-1).innerText")
            assert "Informations insuffisantes" in result["abstention"]
            shot("05_abstention")
        elif args.phase == "dashboard":
            t = time.perf_counter()
            click("Dashboard Dataviz", "label")
            b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8", timeout=60)
            result["dashboard_first_seconds"] = time.perf_counter() - t
            result["tabs"] = b.js("[...document.querySelectorAll('[role=tab]')].map(e=>e.innerText)")
            assert len(result["tabs"]) == 4
            top()
            shot("06_dashboard_filtres")
            b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'start',behavior:'instant'})")
            shot("07_dashboard_kpi_vue_ensemble")
            result["metrics"] = b.js("[...document.querySelectorAll('.st-key-analytics_kpis [data-testid=stMetric]')].map(e=>e.innerText)")
            for name, image in [("Passages", "08_passages"), ("Mots-clés", "09_mots_cles"), ("Comparaison", "10_comparaison")]:
                click(name, "[role=tab]")
                b.js("document.querySelector('[role=tablist]').scrollIntoView({block:'start',behavior:'instant'})")
                shot(image)
            b.js("[...document.querySelectorAll('h3')].find(e=>e.innerText.includes('Exporter les analyses')).scrollIntoView({block:'start',behavior:'instant'})")
            shot("11_exports_csv")
            download_dir = OUT / ("downloads_" + datetime.now().strftime("%H%M%S"))
            download_dir.mkdir()
            b.call("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(download_dir)})
            result["download_controls"] = b.js("document.querySelectorAll('[data-testid=stDownloadButton]').length")
            assert result["download_controls"] == 8
            for i in range(8):
                b.js(f"document.querySelectorAll('[data-testid=stDownloadButton] button')[{i}].click()")
                time.sleep(.25)
            deadline = time.monotonic() + 20
            while len(list(download_dir.glob('*.csv'))) < 8 and time.monotonic() < deadline:
                time.sleep(.2)
            files = list(download_dir.glob("*.csv"))
            assert len(files) == 8
            result["downloads"] = [str(p.relative_to(ROOT)) for p in files]
            from frontend.dashboard import Dashboard
            with httpx.Client(trust_env=False, timeout=15) as client:
                payload = client.get("http://127.0.0.1:8000/analytics").json()
            tables = {"resume": [payload["summary"]], "formats": payload["format_distribution"],
                      "statistiques_chunks": [payload["chunk_statistics"]], "documents": payload["documents"],
                      "histogramme": payload["chunk_histogram"], "mots_cles_affiches": payload["keyword_frequencies"],
                      "themes": payload["theme_frequencies"], "configurations": payload["configurations"]}
            result["csv_exact"] = {name: (download_dir / f"webcognitive_{name}.csv").read_bytes() == Dashboard.csv_bytes(rows)
                                   for name, rows in tables.items()}
            assert all(result["csv_exact"].values())
            before_stamp = b.js("[...document.querySelectorAll('[data-testid=stCaptionContainer]')].find(e=>e.innerText.startsWith('Données consultées')).innerText")
            time.sleep(1.1)
            click("Actualiser les analyses")
            b.wait("[...document.querySelectorAll('[data-testid=stCaptionContainer]')].some(e=>e.innerText.startsWith('Données consultées') && e.innerText!==" + json.dumps(before_stamp) + ")")
            result["refresh_changed_timestamp"] = True
            # Contrôle du filtre lexical par saisie réelle et soumission du formulaire.
            b.js("document.querySelector('input[aria-label=\"Mot-clé à explorer\"]').focus()")
            b.call("Input.insertText", {"text": "sauvegarde"})
            click("Appliquer les filtres")
            click("Mots-clés", "[role=tab]")
            b.wait("document.body.textContent.includes('Filtre lexical actif : sauvegarde')")
            click("Assistant IA", "label")
            b.wait("document.querySelectorAll('[data-testid=stChatMessage]').length===4")
            result["history_preserved"] = True
            click("Dashboard Dataviz", "label")
            b.wait("document.body.textContent.includes('Filtre lexical actif : sauvegarde')")
            result["filter_preserved"] = b.js("document.querySelector('input[aria-label=\"Mot-clé à explorer\"]').value==='sauvegarde'")
            assert result["filter_preserved"]
            click("Mots-clés", "[role=tab]")
            top()
            shot("12_filtre_conserve")
            click("Réinitialiser les filtres")
            b.wait("document.querySelector('input[aria-label=\"Mot-clé à explorer\"]').value===''")
            result["filters_reset"] = True
        else:
            click("Assistant IA", "label")
            b.wait("!!document.querySelector('textarea')")
            result["viewports"] = []
            for width, height in [(1366, 768), (768, 1024), (375, 812), (812, 375)]:
                b.call("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
                time.sleep(.7)
                top()
                result["viewports"].append(b.js("({width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,mainWidth:document.querySelector('.stMain').scrollWidth})"))
                shot(f"responsive_{width}x{height}")
            desktop()
            b.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
            result["reduced_motion"] = b.js("matchMedia('(prefers-reduced-motion: reduce)').matches")
            focus = []
            for _ in range(16):
                for kind in ["keyDown", "keyUp"]:
                    b.call("Input.dispatchKeyEvent", {"type": kind, "key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9})
                focus.append(b.js("(()=>{const e=document.activeElement;return {tag:e.tagName,label:e.getAttribute('aria-label')||e.innerText?.slice(0,70)||'',outline:getComputedStyle(e).outlineStyle}})()"))
            result["keyboard_focus"] = focus
        result["success"] = True
    except Exception as error:
        result["success"] = False
        result["error"] = str(error)
        raise
    finally:
        checkpoint()
        b.ws.close()
    print(json.dumps({"phase": args.phase, "success": result["success"], "captures": result["captures"]}))


if __name__ == "__main__":
    main()
