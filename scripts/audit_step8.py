"""Inventaire final en lecture seule ; aucune ouverture du client ChromaDB."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/step8"


def fingerprints():
    """Inclut données et livrables antérieurs, hors caches Python."""
    folders = ("data", "docs", "reports")
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in folders for p in sorted((ROOT / folder).rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
            and not p.is_relative_to(OUT) and not p.is_relative_to(ROOT / "docs/step8_assets")
            and "step8" not in p.name and not p.name.startswith("rapport_final")}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if "--after" in sys.argv:
        before = json.loads((OUT / "integrity_before.json").read_text(encoding="utf-8"))
        after = fingerprints()
        changed = [p for p in before if before[p] != after.get(p)]
        appended_logs = {}
        for name in changed:
            if not name.endswith(".log"):
                continue
            content = (ROOT / name).read_bytes()
            digest = hashlib.sha256()
            prefix = 0
            matched = digest.hexdigest() == before[name]
            for line in content.splitlines(keepends=True):
                if matched:
                    break
                digest.update(line)
                prefix += len(line)
                matched = digest.hexdigest() == before[name]
            if matched:
                appended_logs[name] = {"original_prefix_bytes": prefix, "appended_bytes": len(content)-prefix}
        changed_references = [p for p in changed if p not in appended_logs]
        data_names = [p for p in before if p.startswith("data/")]
        result = {"checked": len(before), "changed": changed, "unchanged": not changed,
                  "runtime_logs_appended_verified": appended_logs,
                  "references_excluding_appended_logs": len(before)-len(appended_logs),
                  "changed_reference_files": changed_references,
                  "reference_files_unchanged": not changed_references,
                  "data_files_checked": len(data_names), "data_files_unchanged": all(before[p]==after.get(p) for p in data_names)}
        (OUT / "integrity_after.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(result)
        return int(bool(changed_references))
    target = OUT / "integrity_before.json"
    if target.exists():
        raise RuntimeError("Inventaire initial existant : utiliser --after, sans l'écraser.")
    target.write_text(json.dumps(fingerprints(), indent=2), encoding="utf-8")
    raw = [p for p in (ROOT / "data/raw").rglob("*") if p.is_file()]
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "data/processed").rglob("*.json")]
    mismatches = [d["source_path"] for d in docs if hashlib.sha256((ROOT / "data/raw" / d["source_path"]).read_bytes()).hexdigest() != d["metadata"]["sha256"]]
    bundles = []
    for folder in sorted((ROOT / "data/vectorized").iterdir()):
        if not folder.is_dir():
            continue
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        chunks = [json.loads(line) for line in (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        ids = [c["chunk_id"] for c in chunks]
        assert len(ids) == len(set(ids)) and ids == manifest["chunk_ids"]
        bundles.append({"configuration": folder.name, "chunks": len(chunks), "unique_ids": len(set(ids)), "manifest": manifest})
    matrix = np.load(ROOT / "data/vectorized/size_500_overlap_100/embeddings.npy", mmap_mode="r")
    versions = {package: importlib.metadata.version(package) for package in ("pytest", "chromadb", "fastapi", "streamlit", "plotly", "sentence-transformers", "torch", "pandas", "numpy", "reportlab")}
    git = {cmd: subprocess.run(["git", *cmd.split()], cwd=ROOT, text=True, capture_output=True).stdout for cmd in ("status --short", "log -3 --oneline", "diff --stat", "diff --check")}
    result = {"date": datetime.now(timezone.utc).isoformat(), "identity": subprocess.check_output(["whoami"], text=True).strip(), "python": sys.version,
              "versions": versions, "raw_extensions": dict(Counter(p.suffix.lower() for p in raw)), "documents": len(docs), "characters": sum(d["nombre_caracteres"] for d in docs),
              "raw_sha_mismatches": mismatches, "bundles": bundles, "embeddings": {"shape": list(matrix.shape), "dtype": str(matrix.dtype), "finite": bool(np.isfinite(matrix).all())}, "git": git}
    (OUT / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("bundles", "git")}, ensure_ascii=False, indent=2))
    return int(bool(mismatches))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
