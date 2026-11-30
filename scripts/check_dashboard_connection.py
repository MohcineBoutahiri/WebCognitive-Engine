"""Vérifie la liaison réellement affichée par Streamlit et l'actualisation HTTP."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import httpx
import capture_report_screenshots as capture

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/step7/connection_check"


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",type=Path,required=True)
    args=parser.parse_args()
    capture.OUT=REPORTS / "screenshots"
    capture.OUT.mkdir(exist_ok=True)
    b=capture.Browser(args.profile)
    try:
        b.call("Page.navigate",{"url":"http://127.0.0.1:8501"})
        b.wait("document.body && document.body.innerText.includes('Dashboard Dataviz')")
        b.js("[...document.querySelectorAll('label')].find(e=>e.innerText.trim()==='Dashboard Dataviz').click()")
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8",timeout=60)
        b.js("[...document.querySelectorAll('summary')].find(e=>e.innerText.includes('Version et actualisation')).click()")
        b.wait("document.body.innerText.includes('Version analytique : step7.3')")
        body=b.js("document.body.innerText")
        assert "API utilisée : http://127.0.0.1:8000" in body
        with httpx.Client(trust_env=False,timeout=10) as c:
            payload=c.get('http://127.0.0.1:8000/analytics').json()
        assert payload['analytics_instance'][:12] in body
        before=(REPORTS/'backend.stdout.log').read_text(errors='replace').count('GET /analytics')
        b.screenshot('dashboard_connection.png')
        b.js("[...document.querySelectorAll('button')].find(e=>e.innerText.trim()==='Actualiser les analyses').click()")
        for attempt in range(50):
            time.sleep(.2)
            after=(REPORTS/'backend.stdout.log').read_text(errors='replace').count('GET /analytics')
            if after >= before+2: break
        assert after>=before+2, 'Le clic doit interroger réellement l’API pour les deux vues.'
        b.wait("document.querySelectorAll('[data-testid=stPlotlyChart]').length===8")
        b.js("document.querySelector('.st-key-analytics_kpis').scrollIntoView({block:'center',behavior:'instant'})")
        time.sleep(.5)
        b.screenshot('kpis_refreshed.png')
        result={'checked_at':datetime.now().astimezone().isoformat(timespec='seconds'),
                'frontend_url':'http://127.0.0.1:8501','backend_url':'http://127.0.0.1:8000',
                'analytics_revision':payload['analytics_revision'],'analytics_instance':payload['analytics_instance'],
                'summary':payload['summary'],'refresh_http_requests':after-before,'eight_charts':True,'success':True}
        (REPORTS/'browser_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        b.ws.close()


if __name__=='__main__':
    main()
