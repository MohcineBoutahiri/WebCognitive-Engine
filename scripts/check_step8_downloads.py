"""Clique les vrais téléchargements et filtres, puis contrôle les CSV reçus."""
from datetime import datetime
import json
from pathlib import Path
import time
from uuid import uuid4
import pandas as pd
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/step8"


def main():
    b = capture.Browser(Path((OUT / "browser_profile.txt").read_text(encoding="utf-8-sig").strip()))
    download = OUT / ("downloads-" + uuid4().hex)
    download.mkdir()
    result = {"date": datetime.now().astimezone().isoformat(), "download_directory": download.relative_to(ROOT).as_posix()}
    try:
        b.call("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(download.resolve())})
        b.wait("document.querySelectorAll('[data-testid=stDownloadButton]').length===8")
        b.js("[...document.querySelectorAll('button')].find(e=>e.innerText.trim()==='Réinitialiser les filtres').click()")
        b.wait("document.body.innerText.includes('Sélection : 30 documents')")
        time.sleep(.5)
        for index in range(8):
            b.js(f"document.querySelectorAll('[data-testid=stDownloadButton] button')[{index}].click()")
            end = time.monotonic()+15
            while len(list(download.glob("*.csv"))) < index+1 and time.monotonic()<end:
                time.sleep(.1)
            assert len(list(download.glob("*.csv"))) == index+1
        tables = {p.stem: pd.read_csv(p) for p in download.glob("*.csv")}
        assert tables["webcognitive_resume"].iloc[0]["documents"] == 30
        assert tables["webcognitive_resume"].iloc[0]["chunks"] == 2768
        assert len(tables["webcognitive_documents"]) == 30
        assert len(tables["webcognitive_configurations"]) == 3
        result["full_downloads"] = {key: len(value) for key,value in tables.items()}
        result["full_summary"] = {k: None if pd.isna(v) else v for k,v in tables["webcognitive_resume"].iloc[0].to_dict().items()}
        for format_name in ("HTML", "DOCX", "TXT"):
            b.js("document.querySelector('[data-testid=stMultiSelect] button[aria-label=\"Remove " + format_name + "\"]').click()")
        b.js("document.querySelector('[data-testid=stTextInput] input').focus()")
        b.call("Input.insertText", {"text": "sauvegarde"})
        b.js("[...document.querySelectorAll('button')].find(e=>e.innerText.trim()==='Appliquer les filtres').click()")
        b.wait("document.body.innerText.includes('Sélection : 12 documents')")
        b.wait("document.body.innerText.includes('Filtre lexical actif : sauvegarde')")
        time.sleep(.5)
        b.js("document.querySelectorAll('[data-testid=stDownloadButton] button')[0].click()")
        end = time.monotonic()+15
        # Chrome headless peut remplacer le même nom, au lieu de créer « (1) ».
        filtered = download / "webcognitive_resume.csv"
        while time.monotonic()<end:
            if pd.read_csv(filtered).iloc[0]["documents"] == 12:
                break
            time.sleep(.1)
        summary = pd.read_csv(filtered).iloc[0].to_dict()
        assert summary["documents"] == 12 and summary["characters"] == 708381 and summary["chunks"] == 2174
        result["filtered_summary_download"] = {k: None if pd.isna(v) else v for k,v in summary.items()}
        capture.OUT = ROOT / "docs/step8_assets/screenshots"
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'center',behavior:'instant'})")
        time.sleep(.5)
        b.screenshot("filtre_pdf_final.png")
        b.js("[...document.querySelectorAll('button')].find(e=>e.innerText.trim()==='Réinitialiser les filtres').click()")
        b.wait("document.body.innerText.includes('Sélection : 30 documents')")
        assert b.js("document.querySelector('[data-testid=stTextInput] input').value") == ""
        result["reset_restored_30_and_cleared_keyword"] = True
        result["success"] = True
        (OUT / "downloads_validation.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        b.ws.close()


if __name__ == "__main__":
    main()
