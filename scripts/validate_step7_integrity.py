"""Compare les fichiers antérieurs à la mission, sans écrire dans les données sources."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports/step7"
ALLOWED = {"frontend\\app.py", "src\\api\\main.py", "tests\\test_step6\\test_real_frontend.py", "tests\\test_step4\\test_api.py"}


def main() -> int:
    baseline = json.loads((OUTPUT / "initial_files_sha256.json").read_text(encoding="utf-8"))
    changed = []
    for name, expected in baseline.items():
        file = ROOT / name
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            changed.append(name)
    unexpected = [name for name in changed if name.replace("/", "\\") not in ALLOWED]
    report = {"existing_files_checked": len(baseline), "intentionally_modified": sorted(changed),
              "unexpected_changes": unexpected, "data_files_checked": sum(name.startswith("data") for name in baseline),
              "previous_reports_and_docs_unchanged": not any(name.startswith(("reports", "docs")) for name in changed),
              "success": not unexpected}
    (OUTPUT / "integrity_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
