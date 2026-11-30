"""Lancement explicite d'une seule paire API/Streamlit sur une copie ChromaDB existante."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import httpx

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/step7/connection_check"


def resolve_database(requested: Path | None) -> Path:
    """Choisit une copie explicite ou portable, sans ouvrir la production."""
    if requested is None:
        portable = ROOT / "data/demo_chroma"
        previous = ROOT / "reports/step7/final_correction/processes.json"
        if (portable / "chroma.sqlite3").is_file():
            requested = portable
        elif previous.is_file():
            prior = json.loads(previous.read_text(encoding="utf-8-sig"))
            requested = Path(prior["copy"]) / "chroma"
        else:
            raise ValueError("Copie absente : fournir --db <copie_ChromaDB> ; voir docs/installation_step8.md.")
    database = requested.resolve()
    production = (ROOT / "data/chroma_db").resolve()
    if database == production or database.is_relative_to(production) or not (database / "chroma.sqlite3").is_file():
        raise ValueError("Indiquer une copie ChromaDB existante, distincte de la base de production.")
    return database


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=8501)
    args = parser.parse_args()
    try:
        database = resolve_database(args.db)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    if not all(1 <= port <= 65535 for port in (args.backend_port, args.frontend_port)):
        parser.error("Ports compris entre 1 et 65535 requis.")
    if args.backend_port == args.frontend_port:
        parser.error("Les deux ports doivent être distincts.")
    for port in (args.backend_port, args.frontend_port):
        with socket.socket() as probe:
            try: probe.bind(("127.0.0.1", port))
            except OSError: parser.error(f"Port {port} occupé ; aucun processus existant n'est arrêté par ce script.")
    REPORTS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("WEBCOGNITIVE_ADMIN_TOKEN", None)
    env.update(WEBCOGNITIVE_CHROMA_PATH=str(database), WEBCOGNITIVE_ALLOW_INDEX="0", HF_HUB_OFFLINE="1",
               WEBCOGNITIVE_ARTIFACTS=str(ROOT / "data/vectorized/size_500_overlap_100"),
               OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", WEBCOGNITIVE_API_URL=f"http://127.0.0.1:{args.backend_port}",
               WEBCOGNITIVE_API_TIMEOUT="180")
    commands = {
        "backend": [sys.executable,"scripts/run_step4.py","--mode","serve","--port",str(args.backend_port)],
        "frontend": [sys.executable,"-m","streamlit","run","frontend/app.py","--server.address","127.0.0.1",
                     "--server.port",str(args.frontend_port),"--server.headless","true"]}
    state = {"api_url":env["WEBCOGNITIVE_API_URL"],"frontend_url":f"http://127.0.0.1:{args.frontend_port}",
             "database":str(database),"artifacts":env["WEBCOGNITIVE_ARTIFACTS"]}
    for name, command in commands.items():
        with (REPORTS / f"{name}.stdout.log").open("wb") as out, (REPORTS / f"{name}.stderr.log").open("wb") as err:
            process = subprocess.Popen(command,cwd=ROOT,env=env,stdout=out,stderr=err,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        state[name] = process.pid
    (REPORTS / "active_servers.json").write_text(json.dumps(state,indent=2),encoding="utf-8")
    with httpx.Client(trust_env=False,timeout=2) as client:
        for attempt in range(45):
            try:
                response = client.get(state["api_url"]+"/analytics")
                response.raise_for_status()
                payload = response.json()
                if payload.get("analytics_revision") != "step7.3":
                    raise RuntimeError("Le serveur ne correspond pas à la révision attendue.")
                state["analytics_revision"] = payload["analytics_revision"]
                state["analytics_instance"] = payload["analytics_instance"]
                (REPORTS / "active_servers.json").write_text(json.dumps(state,indent=2),encoding="utf-8")
                print(json.dumps({"api":state["api_url"],"dashboard":state["frontend_url"],"revision":payload["analytics_revision"],
                                  "summary":payload["summary"]},ensure_ascii=False,indent=2))
                return
            except (httpx.HTTPError, ValueError):
                time.sleep(1)
    raise RuntimeError("Démarrage incomplet ; consulter les journaux dans reports/step7/connection_check.")


if __name__ == "__main__":
    main()
