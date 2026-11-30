"""Captures réelles des services locaux par Chrome DevTools, sans indexation.

Le navigateur doit déjà être lancé avec un profil de test et un port DevTools.
Ce script ne modifie ni l'application, ni sa configuration, ni ses données.
"""
import argparse
import base64
from datetime import datetime
import json
from pathlib import Path
import time
import httpx
import websocket

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/report_assets/screenshots"


class Browser:
    def __init__(self, profile):
        port = int((profile / "DevToolsActivePort").read_text().splitlines()[0])
        pages = httpx.get(f"http://127.0.0.1:{port}/json/list", trust_env=False).json()
        page = next(p for p in pages if p["type"] == "page")
        self.ws = websocket.create_connection(page["webSocketDebuggerUrl"], suppress_origin=True, timeout=15)
        self.sequence = 0
        self.call("Page.enable")
        self.call("Runtime.enable")
        self.call("Emulation.setDeviceMetricsOverride", {"width": 1180, "height": 1000, "deviceScaleFactor": 2, "mobile": False})

    def call(self, method, params=None):
        self.sequence += 1
        self.ws.send(json.dumps({"id": self.sequence, "method": method, "params": params or {}}))
        while True:
            data = json.loads(self.ws.recv())
            if data.get("id") == self.sequence:
                if "error" in data:
                    raise RuntimeError(data["error"]["message"])
                return data.get("result", {})

    def js(self, expression):
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        if "exceptionDetails" in result:
            raise RuntimeError("Évaluation navigateur impossible")
        return result.get("result", {}).get("value")

    def wait(self, condition, timeout=180):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.js(condition):
                return
            time.sleep(.2)
        raise RuntimeError("État attendu non observé dans le navigateur")

    def screenshot(self, name, selector=None):
        params = {"format": "png", "captureBeyondViewport": False}
        if selector:
            self.js("(()=>{const e=[...document.querySelectorAll(" + json.dumps(selector) + ")].at(-1);if(e)e.scrollIntoView({block:'center'})})()")
            time.sleep(.2)
            rect = self.js("(()=>{const e=[...document.querySelectorAll(" + json.dumps(selector) + ")].at(-1);if(!e)return null;"
                           "const r=e.getBoundingClientRect();return {x:Math.max(0,r.x+scrollX-12),y:Math.max(0,r.y+scrollY-12),"
                           "width:r.width+24,height:r.height+24,scale:1}})()")
            if rect and rect["width"] > 0 and rect["height"] > 0:
                params["clip"] = rect
                params["captureBeyondViewport"] = True
        image = self.call("Page.captureScreenshot", params)
        (OUT / name).write_bytes(base64.b64decode(image["data"]))

    def type_question(self, question):
        assert self.js("(()=>{const e=document.querySelector('textarea');if(!e||e.disabled)return false;e.focus();return true})()")
        self.call("Input.insertText", {"text": question})

    def screenshot_stats(self):
        """Cadrage réel des premières lignes du JSON, formatage natif de Chrome."""
        if not self.js("document.querySelector('pre').innerText.includes('\\n')"):
            for kind in ("mousePressed", "mouseReleased"):
                self.call("Input.dispatchMouseEvent", {"type": kind, "x": 146, "y": 10,
                          "button": "left", "clickCount": 1})
        self.wait("document.querySelector('pre').innerText.includes('\\n')", timeout=5)
        shot = self.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False,
                         "clip": {"x": 0, "y": 0, "width": 800, "height": 155, "scale": 1}})
        (OUT / "stats.png").write_bytes(base64.b64decode(shot["data"]))

    def send(self):
        for kind in ("keyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", {"type": kind, "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    browser = Browser(args.profile)
    report = {"captured_at": datetime.now().isoformat(timespec="seconds"), "captures": [], "missing": [],
              "production_index_called": False, "notes": "Captures de vraies pages ; aucun écran reconstruit."}
    def save(name, title, step, selector=None, url="http://127.0.0.1:8502"):
        browser.screenshot(name, selector)
        report["captures"].append({"file": name, "title": title, "step": step, "url": url})
    try:
        browser.call("Page.navigate", {"url": "http://127.0.0.1:8502"})
        browser.wait("document.body.innerText.includes('FastAPI connecté')")
        time.sleep(.5)
        save("streamlit_accueil.png", "Vue générale de l'interface Streamlit réellement exécutée", 6)
        q = "Pourquoi le paiement d'une rançon est-il déconseillé ?"
        browser.type_question(q)
        save("streamlit_question.png", "Question saisie avant son envoi au moteur", 6)
        browser.send()
        browser.wait("document.body.innerText.includes('ne garantit pas la récupération') && !document.querySelector('textarea').disabled")
        save("streamlit_reponse.png", "Réponse réelle sur le paiement avec citation documentaire", 6,
             '[data-testid="stChatMessage"]:last-of-type')
        browser.type_question("Comment protéger les sauvegardes contre les rançongiciels ?")
        browser.send()
        browser.wait("document.querySelectorAll('[data-testid=stChatMessage]').length>=4 && document.body.innerText.includes('Page 9') && !document.querySelector('textarea').disabled")
        browser.js("(()=>{const a=[...document.querySelectorAll('[data-testid=stExpander]')];const e=a.find(e=>e.innerText.includes('Page 9'));if(e){e.scrollIntoView({block:'center'});e.querySelector('summary').click();}})()")
        browser.wait("document.body.innerText.includes('CERTFR-2020-CTI-012.pdf')")
        time.sleep(.3)
        save("streamlit_source_pdf.png", "Source PDF développée : document, page 9 et passage exact", 6,
             '[data-testid="stExpander"]:last-of-type')
        save("streamlit_historique.png", "Historique réel des deux questions dans la session", 6)
        browser.type_question("Quelle météo fera-t-il demain à Tokyo ?")
        browser.send()
        browser.wait("document.body.innerText.includes('Informations insuffisantes dans les passages disponibles') && !document.querySelector('textarea').disabled")
        save("streamlit_abstention.png", "Abstention réelle pour une question hors corpus", 6)
        report["conversation_text"] = browser.js("document.body.innerText")
        # Swagger et JSON : GET uniquement sur l'API existante de démonstration.
        browser.call("Page.navigate", {"url": "http://127.0.0.1:8769/docs"})
        try:
            browser.wait("document.body.innerText.includes('/ask') && document.body.innerText.includes('/health')", timeout=25)
            save("swagger.png", "Documentation Swagger réelle des routes FastAPI", 4, url="http://127.0.0.1:8769/docs")
        except RuntimeError:
            report["missing"].append("Swagger : ressources navigateur non chargées")
        browser.call("Page.navigate", {"url": "http://127.0.0.1:8769/stats"})
        browser.wait("document.body.innerText.includes('2768')", timeout=15)
        browser.screenshot_stats()
        report["captures"].append({"file": "stats.png", "title": "Premières lignes de GET /stats, formatage natif Chrome",
                                   "step": 4, "url": "http://127.0.0.1:8769/stats"})
        report["missing"].append("Capture manuelle annoncée avec S4/S5 : fichier non fourni")
        report["missing"].append("Erreur de connexion affichée dans un navigateur : non capturée ; test AppTest archivé")
    finally:
        (OUT / "capture_manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        browser.ws.close()
    print(f"Captures réelles : {len(report['captures'])}")


if __name__ == "__main__":
    main()
