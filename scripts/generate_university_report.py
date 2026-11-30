"""Rapport universitaire illustré : lecture seule du projet, aucun appel d'indexation.

PDF et figures sont régénérés depuis le Markdown éditable et les preuves locales.
Requiert reportlab, matplotlib, pandas, numpy, pdfplumber et pypdfium2.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import html
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import textwrap
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, Image, KeepTogether,
                               PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "report_assets"
DATA = ASSETS / "data"
FIGURES = ASSETS / "figures"
SOURCE = DOCS / "rapport_universitaire_etapes_1_6.md"
PDF = DOCS / "rapport_universitaire_etapes_1_6.pdf"
NAVY, TEAL, GREY = "#163247", "#167B86", "#536572"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_files():
    result = {}
    for folder in ("data", "src", "frontend", "tests"):
        for p in (ROOT / folder).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                result[str(p.relative_to(ROOT))] = digest(p)
    for name in ("README.md", "requirements.txt", "pytest.ini", ".streamlit/config.toml"):
        result[name] = digest(ROOT / name)
    return result


def audit():
    """Recoupe fichiers, CSV, matrice existante et XML ; n'ouvre pas ChromaDB."""
    for p in (DATA, FIGURES, ASSETS / "screenshots", ASSETS / "rendered"):
        p.mkdir(parents=True, exist_ok=True)
    raw = sorted(p for p in (ROOT / "data/raw").rglob("*") if p.is_file())
    counts = Counter(p.suffix[1:].upper() for p in raw)
    assert counts == {"PDF": 12, "HTML": 11, "DOCX": 4, "TXT": 3}, "Actualiser le texte du rapport : corpus modifié"
    inventory = pd.DataFrame([{"source": str(p.relative_to(ROOT / "data/raw")), "format": p.suffix[1:].upper(),
                               "bytes": p.stat().st_size, "sha256": digest(p)} for p in raw])
    inventory.to_csv(DATA / "inventaire_corpus.csv", index=False, encoding="utf-8-sig")
    formats = pd.DataFrame([{"format": k, "documents": counts[k]} for k in ("PDF", "HTML", "DOCX", "TXT")])
    formats.to_csv(DATA / "corpus_formats.csv", index=False, encoding="utf-8-sig")
    extraction = pd.read_csv(ROOT / "reports/step2_extraction_report.csv")
    assert len(extraction) == len(raw) == 30
    assert not extraction["status"].eq("échec").any()
    assert extraction["cleaned_characters"].sum() == 894958
    cleaned = extraction.groupby("format", as_index=False).agg(documents=("document", "size"),
                                                               caracteres=("cleaned_characters", "sum"))
    cleaned.to_csv(DATA / "extraction_par_format.csv", index=False, encoding="utf-8-sig")
    chunking = pd.read_csv(ROOT / "reports/step3_comparison.csv")
    assert list(chunking["chunks"]) == [4526, 2768, 1672]
    chunking.to_csv(DATA / "comparaison_chunking.csv", index=False, encoding="utf-8-sig")
    bundle = ROOT / "data/vectorized/size_500_overlap_100"
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    for filename, expected in manifest["artifacts"].items():
        assert digest(bundle / filename) == expected, f"Artefact altéré : {filename}"
    matrix = np.load(bundle / "embeddings.npy", mmap_mode="r", allow_pickle=False)
    assert matrix.shape == (2768, 384) and matrix.dtype == np.float32
    norms = np.linalg.norm(matrix.astype(np.float64), axis=1)
    assert np.isfinite(matrix).all() and np.allclose(norms, 1, atol=1e-5)
    chunks = [json.loads(line) for line in (bundle / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(chunks) == len({c["chunk_id"] for c in chunks}) == manifest["chunks"] == 2768
    assert [c["chunk_id"] for c in chunks] == manifest["chunk_ids"]
    vector = {"rows": len(matrix), "dimension": matrix.shape[1], "dtype": str(matrix.dtype),
              "norm_min": float(norms.min()), "norm_max": float(norms.max()),
              "model": manifest["model"], "first_components": matrix[0, :8].tolist()}
    pd.DataFrame([{k: v for k, v in vector.items() if k != "first_components"}]).to_csv(DATA / "vecteurs.csv", index=False)
    query_rows = pd.read_csv(ROOT / "reports/step5_retrieval_queries.csv")
    retrieval = pd.read_csv(ROOT / "reports/step5_retrieval_comparison.csv")
    hits = query_rows.groupby("variant").agg(questions=("question_id", "size"),
                                             questions_avec_reference=("recall_known_at_k", lambda x: int((x > 0).sum())))
    assert hits.loc["baseline", "questions_avec_reference"] == 9 and hits.loc["selected", "questions_avec_reference"] == 12
    retrieval = retrieval.merge(hits, on="variant")
    assert np.allclose(retrieval["mrr_at_k"], [.39814814814814814, .625])
    retrieval.to_csv(DATA / "pertinence_avant_apres.csv", index=False, encoding="utf-8-sig")
    suites = []
    for name in ("pytest_step2.xml", "step3_tests.xml", "step4_tests.xml", "index_global_pytest.xml",
                 "step6_global_pytest.xml", "step6_final_pytest.xml"):
        suite = ET.parse(ROOT / "reports" / name).getroot().find("testsuite")
        suites.append({"file": name, **{key: suite.get(key) for key in ("tests", "failures", "errors", "skipped", "time", "timestamp")}})
    pd.DataFrame(suites).to_csv(DATA / "campagnes_pytest.csv", index=False, encoding="utf-8-sig")
    tree = ET.parse(ROOT / "reports/step6_global_pytest.xml").getroot()
    by_stage = Counter(t.get("classname").split(".")[1] for t in tree.iter("testcase"))
    assert sum(by_stage.values()) == 217
    stages = pd.DataFrame([{"etape": int(k[-1]), "tests": n} for k, n in sorted(by_stage.items())])
    stages.to_csv(DATA / "tests_campagne_217.csv", index=False)
    index = json.loads((ROOT / "reports/index_endpoint_http.json").read_text(encoding="utf-8"))
    assert index["success"] and not index["production_index_called"]
    assert index["checks"]["first_index"]["records_sha256"] == index["checks"]["second_index"]["records_sha256"]
    frontend = json.loads((ROOT / "reports/step6_real_validation.json").read_text(encoding="utf-8"))
    assert frontend["success"] and not frontend["changed_protected_files"]
    assert len(frontend["production_before"]) == 103
    evidence = ["README.md", "docs/validation_step2.md", "docs/validation_step3.md", "docs/validation_step4.md",
                "docs/validation_step5.md", "docs/step5_guide.md", "docs/validation_index_endpoint.md",
                "docs/validation_step6.md", "docs/step6_guide.md", "reports/step2_extraction_report.csv",
                "reports/step3_comparison.csv", "reports/step3_embeddings_500_100.csv",
                "reports/step5_retrieval_queries.csv", "reports/step5_retrieval_comparison.csv",
                "reports/index_endpoint_http.json", "reports/step6_global_pytest.xml",
                "reports/step6_final_pytest.xml", "reports/step6_real_validation.json"]
    paths = {name: digest(ROOT / name) for name in evidence}
    for path in list((ROOT / "src").rglob("*.py")) + list((ROOT / "frontend").glob("*.py")):
        paths[str(path.relative_to(ROOT))] = digest(path)
    metadata = {"audited_at": datetime.now().isoformat(timespec="seconds"), "formats": dict(counts),
                "vector": vector, "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "evidence_sha256": paths, "tests_by_stage": by_stage,
                "runtime_versions": {n: importlib.metadata.version(n) for n in ("reportlab", "matplotlib", "pandas", "numpy", "pypdfium2")}}
    (DATA / "audit_sources.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    # Exemples tirés des fichiers, sans texte ou réponse inventés.
    (DATA / "exemples_reels.json").write_text(json.dumps({"chunk": chunks[0], "frontend_exchanges": frontend["exchanges"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    return formats, cleaned, chunking, retrieval, stages


def save_figure(fig, name):
    fig.savefig(FIGURES / (name + ".png"), dpi=260, bbox_inches="tight", facecolor="white")
    fig.savefig(FIGURES / (name + ".pdf"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def charts(formats, cleaned, chunking, retrieval, stages):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": NAVY, "text.color": NAVY,
                         "axes.titleweight": "bold", "axes.titlesize": 13})
    fig, ax = plt.subplots(figsize=(8, 3.3))
    bars = ax.bar(formats["format"], formats["documents"], color=[NAVY, TEAL, "#5C7B8E", "#9BB2BE"], width=.55)
    ax.bar_label(bars, padding=5); ax.set_ylim(0, 14); ax.set_ylabel("Documents (nombre)")
    ax.set_title("Un corpus multi-formats de 30 documents", loc="left", pad=17)
    save_figure(fig, "corpus_formats")
    fig, ax = plt.subplots(figsize=(8, 3))
    bars = ax.bar(cleaned["format"].str.upper(), cleaned["caracteres"], color=TEAL, width=.55)
    ax.bar_label(bars, labels=[f"{n:,}".replace(",", " ") for n in cleaned["caracteres"]], padding=4, fontsize=10)
    ax.ticklabel_format(axis="y", style="plain"); ax.set_ylim(0, 820000)
    ax.set_ylabel("Caractères nettoyés"); ax.set_title("Volume textuel après extraction", loc="left", pad=14)
    save_figure(fig, "extraction")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.7), gridspec_kw={"width_ratios": [2.1, 1]})
    labels = [f"{r['size']} / {r['overlap']}" for _, r in chunking.iterrows()]
    bars = axes[0].bar(labels, chunking["chunks"], color=["#A8BAC4", TEAL, "#A8BAC4"], width=.55)
    axes[0].bar_label(bars, padding=5); axes[0].set_ylim(0, 5200); axes[0].set_ylabel("Chunks (nombre)")
    axes[0].set_xlabel("Taille / chevauchement (caractères)"); axes[0].set_title("Configurations comparées")
    bar = axes[1].bar(["500 / 100"], [2768], color=NAVY, width=.45)
    axes[1].bar_label(bar, padding=5); axes[1].set_ylim(0, 5200); axes[1].set_title("Matrice retenue")
    axes[1].set_ylabel("Vecteurs (nombre)"); axes[1].text(0, 3900, "384 dimensions\nfloat32 · L2", ha="center", fontsize=11)
    fig.tight_layout(w_pad=2); save_figure(fig, "chunking_vecteurs")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.7))
    names = ["Recherche\ninitiale", "Sélection\nexpérimentale"]
    bars = axes[0].bar(names, retrieval["questions_avec_reference"], color=[NAVY, TEAL], width=.55)
    axes[0].bar_label(bars, labels=["9 / 18", "12 / 18"], padding=5)
    axes[0].set_ylim(0, 18); axes[0].set_ylabel("Questions avec référence connue au top 5")
    bars = axes[1].bar(names, retrieval["mrr_at_k"], color=[NAVY, TEAL], width=.55)
    axes[1].bar_label(bars, labels=["0,398", "0,625"], padding=5)
    axes[1].set_ylim(0, 1); axes[1].set_ylabel("MRR@5 (sans unité)")
    fig.tight_layout(w_pad=2); save_figure(fig, "pertinence")
    fig, ax = plt.subplots(figsize=(8, 3.1))
    bars = ax.bar([f"Étape {n}" for n in stages["etape"]], stages["tests"], color=[NAVY, "#506F84", TEAL, "#6F939E", "#345D71"], width=.55)
    ax.bar_label(bars, padding=5); ax.set_ylim(0, 75); ax.set_ylabel("Tests réussis (nombre)")
    ax.set_title("Une seule campagne globale : 217 tests", loc="left", pad=14)
    save_figure(fig, "tests")


def diagram(name, title, rows, notes=None):
    fig, ax = plt.subplots(figsize=(9.2, 2.1 * len(rows) + .5))
    ax.set_xlim(0, 10); ax.set_ylim(0, len(rows) * 2 + .3); ax.axis("off")
    for row_index, (label, items) in enumerate(rows):
        y = len(rows) * 2 - row_index * 2 - .8
        ax.text(.1, y + .85, label, fontsize=11, color=TEAL, fontweight="bold")
        width = 9.3 / len(items)
        for j, item in enumerate(items):
            x = .15 + j * width
            rect = FancyBboxPatch((x, y - .25), width - .22, .9, boxstyle="round,pad=0.04,rounding_size=0.07",
                                 linewidth=1, edgecolor="#B3C4CD", facecolor="#EFF4F6")
            ax.add_patch(rect)
            ax.text(x + (width - .22) / 2, y + .2, item, ha="center", va="center", fontsize=10)
            if j < len(items) - 1:
                ax.annotate("", xy=(x + width, y + .2), xytext=(x + width - .24, y + .2),
                            arrowprops={"arrowstyle": "->", "color": TEAL, "lw": 1.4})
    if notes:
        ax.text(.15, .12, notes, fontsize=9, color=GREY)
    ax.set_title(title, loc="left", fontsize=14, pad=17)
    save_figure(fig, name)


def diagrams():
    diagram("architecture", "Deux chaînes complémentaires, une même provenance", [
        ("PRÉPARATION DU CORPUS · à la demande", ["PDF / HTML\nDOCX / TXT", "Extraction\nnettoyage", "JSON\nstructurés", "Chunks\n500 / 100", "Embeddings\nlocaux"]),
        ("PERSISTANCE · administration contrôlée", ["Bundle vérifié\nSHA-256", "Indexation\nlocale autorisée", "ChromaDB\n2 768 entrées"]),
        ("RÉPONSE À UNE QUESTION · HTTP local", ["Streamlit", "FastAPI\n/ask", "Recherche\nChromaDB", "Contexte +\nsélection Ollama", "Extraits cités\n+ sources"])],
        "L'encodeur est aussi utilisé pour la question. Aucun re-chunking ni re-embedding du corpus à chaque réponse.")
    diagram("chunks", "Du texte au vecteur : continuité et représentation numérique", [
        ("DÉCOUPAGE EN CARACTÈRES", ["Texte nettoyé\n+ offsets", "Segments de\n500 au plus", "Chevauchement\ncible de 100"]),
        ("ENCODAGE LOCAL", ["Chunks +\nmétadonnées", "MiniLM multilingue\nfenêtres si besoin", "Vecteurs L2\n384 composantes"])],
        "Le chevauchement préserve du contexte ; une distance proche ne garantit pas une réponse pertinente.")
    diagram("api", "Contrat HTTP et séparation des responsabilités", [
        ("API EXISTANTE · droits administratifs contrôlés pour /index", ["Client local", "FastAPI\nvalidation", "SearchService /\nIndexingService", "ChromaStore\nChromaDB"])])
    diagram("rag", "Le LLM sélectionne ; le programme vérifie et compose", [
        ("RÉCUPÉRATION", ["Question\n+ top_k", "50 voisins\nChromaDB", "Filtres et\nclassement", "Contexte borné\n6 000 caractères"]),
        ("RÉPONSE EXTRACTIVE ACTUELLE", ["Catalogue\nE1, E2…", "Ollama choisit\n≤ 3 extraits", "Offsets + texte\n+ IDs vérifiés", "Réponse [Sx]\nou abstention"])],
        "La correspondance textuelle n'établit ni l'exhaustivité, ni l'actualité des documents.")


def register_fonts():
    directory = Path(matplotlib.get_data_path()) / "fonts/ttf"
    for name, file in [("Report", "DejaVuSans.ttf"), ("Report-Bold", "DejaVuSans-Bold.ttf"),
                       ("Report-Italic", "DejaVuSans-Oblique.ttf"), ("ReportMono", "DejaVuSansMono.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(directory / file)))
    pdfmetrics.registerFontFamily("Report", normal="Report", bold="Report-Bold", italic="Report-Italic", boldItalic="Report-Bold")


def inline(text):
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r'<font name="ReportMono">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    return text


class Cover(Flowable):
    def __init__(self, text, height):
        Flowable.__init__(self)
        self.width, self.height, self.text = 168 * mm, height, text

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor("#3DB3B4")); c.rect(0, self.height - 50, 72, 5, fill=1, stroke=0)
        def label(text, y, size=12, color="#FFFFFF", font="Report"):
            p = Paragraph(inline(text), ParagraphStyle("Cover", fontName=font, fontSize=size, leading=size * 1.4, textColor=colors.HexColor(color)))
            _, h = p.wrap(self.width, 180)
            p.drawOn(c, 0, y - h)
        label("RAPPORT D'AVANCEMENT UNIVERSITAIRE", self.height - 80, 10, "#A8CCD6")
        label("WebCognitive Engine", self.height - 119, 31, font="Report-Bold")
        label("Du corpus multi-formats au moteur de recherche sémantique et analytique", self.height - 186, 17, "#D8E8EF")
        label("Rapport d'avancement universitaire — Étapes 1 à 6", self.height - 250, 16, font="Report-Bold")
        label("Rançongiciels et cybersécurité des organisations", self.height - 310, 12, "#D8E8EF")
        y = self.height - 384
        for line in self.text.splitlines():
            if line.startswith(("Université", "Formation", "Module", "Étudiant", "Enseignant", "Année", "Date")):
                label(line, y, 11, "#E2EDF2"); y -= 29
        label("Document de synthèse fondé sur le code, les artefacts et les preuves d'exécution locales.\nDataviz et recette finale : perspectives, sans développement dans ce rapport.", 40, 8.6, "#BBD3DE")


class ReportDocument(BaseDocTemplate):
    def __init__(self, filename):
        BaseDocTemplate.__init__(self, str(filename), pagesize=A4, leftMargin=21*mm, rightMargin=21*mm,
                                 topMargin=24*mm, bottomMargin=20*mm,
                                 title="WebCognitive Engine — Rapport universitaire, étapes 1 à 6",
                                 author="À compléter", subject="Avancement du moteur documentaire et RAG local")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)
        self.addPageTemplates(PageTemplate("report", frames=[frame], onPage=self.decorate))
        self.section_pages = {}

    def decorate(self, canvas, doc):
        canvas.saveState()
        if doc.page == 1:
            canvas.setFillColor(colors.HexColor(NAVY)); canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        else:
            canvas.setStrokeColor(colors.HexColor("#CBD7DE")); canvas.line(21*mm, A4[1]-16*mm, A4[0]-21*mm, A4[1]-16*mm)
            canvas.setFont("Report", 8); canvas.setFillColor(colors.HexColor(GREY))
            canvas.drawString(21*mm, A4[1]-12.5*mm, "WEBCOGNITIVE ENGINE  /  RAPPORT UNIVERSITAIRE")
            canvas.drawString(21*mm, 11*mm, "Étapes 1 à 6 · 19 octobre 2026 · état vérifié et réserves explicites")
        canvas.setFont("Report", 8)
        canvas.setFillColor(colors.white if doc.page == 1 else colors.HexColor(GREY))
        canvas.drawRightString(A4[0]-21*mm, 11*mm, str(doc.page))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "H1":
            text = flowable.getPlainText()
            key = flowable._bookmark
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, 0, False)
            self.notify("TOCEntry", (0, text, self.page, key))
            self.section_pages[text] = self.page


def build_pdf():
    register_fonts()
    styles = {
        "Body": ParagraphStyle("Body", fontName="Report", fontSize=10.1, leading=15.2, spaceAfter=9,
                               textColor=colors.HexColor(NAVY), allowWidows=0, allowOrphans=0),
        "H1": ParagraphStyle("H1", fontName="Report-Bold", fontSize=20, leading=25, spaceAfter=15, textColor=colors.HexColor(NAVY), keepWithNext=True),
        "H2": ParagraphStyle("H2", fontName="Report-Bold", fontSize=12, leading=16, spaceBefore=8, spaceAfter=7, textColor=colors.HexColor(TEAL), keepWithNext=True),
        "Small": ParagraphStyle("Small", fontName="Report", fontSize=8.4, leading=11.6, spaceAfter=6, textColor=colors.HexColor(GREY)),
        "Cell": ParagraphStyle("Cell", fontName="Report", fontSize=8.6, leading=12, textColor=colors.HexColor(NAVY), splitLongWords=True),
        "Code": ParagraphStyle("Code", fontName="ReportMono", fontSize=8.2, leading=11.5, leftIndent=9, rightIndent=7,
                               backColor=colors.HexColor("#EFF4F6"), borderPadding=8, spaceBefore=4, spaceAfter=10),
        "Quote": ParagraphStyle("Quote", fontName="Report", fontSize=10.3, leading=16, leftIndent=13, rightIndent=9,
                                backColor=colors.HexColor("#EDF5F6"), borderPadding=10, spaceBefore=8, spaceAfter=12),
    }
    source = SOURCE.read_text(encoding="utf-8")
    pages = source.split("<!-- page -->")
    doc = ReportDocument(PDF)
    story = [Cover(pages[0], doc.height - 5), PageBreak()]
    figure_no = table_no = bookmark_no = 0
    figures, tables = [], []
    for page_index, page in enumerate(pages[1:]):
        lines = page.strip().splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                i += 1; continue
            if line == "<!-- toc -->":
                story.append(Paragraph("Sommaire", styles["H1"].clone("TOCHeading")))
                toc = TableOfContents()
                toc.levelStyles = [ParagraphStyle("TOC", fontName="Report", fontSize=10.2, leading=16.8,
                                                 textColor=colors.HexColor(NAVY), spaceBefore=6, rightIndent=22)]
                story.extend([toc, Spacer(1, 16)])
                i += 1; continue
            if line.startswith("<!--"):
                i += 1; continue
            if line.startswith("# "):
                p = Paragraph(inline(line[2:]), styles["H1"])
                bookmark_no += 1; p._bookmark = f"section-{bookmark_no}"
                story.append(p); i += 1; continue
            if line.startswith("## "):
                story.append(Paragraph(inline(line[3:]), styles["H2"])); i += 1; continue
            if line.startswith("!["):
                match = re.match(r"!\[(.*?)\]\((.*?)\)(?:\s*\{max-height=(\d+)\})?", line)
                if not match: raise ValueError("Image Markdown incorrecte")
                caption, path, max_h = match.groups()
                path = (DOCS / path).resolve()
                if not path.exists():
                    story.append(Paragraph("Illustration manquante : " + inline(caption), styles["Small"]))
                else:
                    from PIL import Image as PILImage
                    with PILImage.open(path) as im: w, h = im.size
                    scale = min(doc.width / w, (float(max_h) if max_h else 255) / h)
                    figure_no += 1
                    cap = f"Figure {figure_no} — {caption}"
                    story.append(KeepTogether([Image(str(path), width=w*scale, height=h*scale), Spacer(1, 5), Paragraph(inline(cap), styles["Small"])]))
                    figures.append({"figure": figure_no, "caption": caption, "asset": str(path.relative_to(ROOT))})
                i += 1; continue
            if line.startswith("Tableau —"):
                table_no += 1
                caption = f"Tableau {table_no} — {line[len('Tableau —'):].strip()}"
                story.append(Paragraph(inline(caption), styles["Small"])); tables.append(caption)
                i += 1; continue
            if line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    cells = lines[i].strip().strip("|").split("|")
                    if not all(re.fullmatch(r"\s*:?-+:?\s*", cell) for cell in cells):
                        rows.append([Paragraph(inline(cell.strip()), styles["Cell"]) for cell in cells])
                    i += 1
                count = len(rows[0])
                weights = {2: [1, 2.2], 3: [1, 1.7, 1.5], 4: [1.2, 1.2, 1.3, 1.4], 5: [1.1, 1.4, 1.4, 1.4, 1.1]}.get(count, [1]*count)
                widths = [doc.width*w/sum(weights) for w in weights]
                table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
                table.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,0), colors.HexColor("#DAE6EB")),
                                          ("VALIGN", (0,0),(-1,-1), "TOP"),
                                          ("ROWBACKGROUNDS", (0,1),(-1,-1), [colors.white, colors.HexColor("#F4F7F8")]),
                                          ("BOTTOMPADDING", (0,0),(-1,-1), 7), ("TOPPADDING", (0,0),(-1,-1), 7),
                                          ("LEFTPADDING", (0,0),(-1,-1), 7), ("RIGHTPADDING", (0,0),(-1,-1), 7),
                                          ("LINEBELOW", (0,0),(-1,0), .6, colors.HexColor("#A9BEC9"))]))
                story.extend([table, Spacer(1, 10)]); continue
            if line.startswith("```"):
                block = []; i += 1
                while i < len(lines) and not lines[i].startswith("```"):
                    block.extend(textwrap.wrap(lines[i], width=80, replace_whitespace=False, drop_whitespace=False) or [""])
                    i += 1
                story.append(Paragraph("<br/>".join(html.escape(x).replace(" ", "&#160;") for x in block), styles["Code"]))
                i += 1; continue
            if line.startswith("> "):
                quotes = []
                while i < len(lines) and lines[i].startswith("> "):
                    quotes.append(lines[i][2:]); i += 1
                story.append(Paragraph(inline(" ".join(quotes)), styles["Quote"])); continue
            if line.startswith("- "):
                story.append(Paragraph("• " + inline(line[2:]), styles["Body"])); i += 1; continue
            paragraph = [line]; i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|!\[|\||```|<!--|Tableau —|> |- )", lines[i].strip()):
                paragraph.append(lines[i].strip()); i += 1
            story.append(Paragraph(inline(" ".join(paragraph)), styles["Body"]))
        if page_index < len(pages[1:]) - 1:
            story.append(PageBreak())
    doc.multiBuild(story)
    (DATA / "plan_pagine.json").write_text(json.dumps(doc.section_pages, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "figures_et_tableaux.json").write_text(json.dumps({"figures": figures, "tables": tables}, ensure_ascii=False, indent=2), encoding="utf-8")


def quality_control(before):
    import pdfplumber
    import pypdfium2 as pdfium
    with pdfplumber.open(PDF) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
        assert 15 <= len(texts) <= 25, f"Pagination à revoir : {len(texts)} pages"
        assert all(len(t) > 70 for t in texts), "Page vide ou presque vide"
        assert "Rançongiciels" in texts[0] and "À compléter" in texts[0]
        for i, text in enumerate(texts, 1):
            assert text.rstrip().endswith(str(i)), f"Pagination absente page {i}"
        outside = []
        for i, page in enumerate(pdf.pages, 1):
            for word in page.extract_words():
                if word["x0"] < 15 or word["x1"] > A4[0]-15 or word["top"] < 10 or word["bottom"] > A4[1]-10:
                    outside.append({"page": i, "text": word["text"]})
        assert not outside, "Texte hors des limites A4"
    document = pdfium.PdfDocument(str(PDF))
    for i in range(len(document)):
        page = document[i]
        bitmap = page.render(scale=1.25)
        bitmap.to_pil().save(ASSETS / "rendered" / f"page_{i+1:02d}.png")
        bitmap.close(); page.close()
    document.close()
    from PIL import Image as PILImage, ImageOps, ImageDraw
    for start in range(0, len(texts), 12):
        sheet = PILImage.new("RGB", (1200, 1305), "#CDD5DC")
        draw = ImageDraw.Draw(sheet)
        for offset, number in enumerate(range(start + 1, min(start + 12, len(texts)) + 1)):
            with PILImage.open(ASSETS / "rendered" / f"page_{number:02d}.png") as page_image:
                sheet.paste(ImageOps.contain(page_image, (285, 410)), ((offset % 4)*300+7, (offset // 4)*435+20))
            draw.text(((offset % 4)*300+8, (offset // 4)*435+4), f"Page {number}", fill="black")
        sheet.save(ASSETS / "rendered" / f"planche_{start//12+1}.png")
    after = protected_files()
    assert before == after, "Un fichier de l'application ou des données a changé"
    report = {"pdf": str(PDF.relative_to(ROOT)), "pages": len(texts), "page_text_characters": [len(t) for t in texts],
              "pagination_checked": True, "accents_checked": True, "text_outside_page": outside,
              "protected_files_unchanged": len(before), "pdf_sha256": digest(PDF),
              "rendered_pages": len(texts), "checked_at": datetime.now().isoformat(timespec="seconds")}
    report["screenshot_sha256"] = {p.name: digest(p) for p in sorted((ASSETS / "screenshots").glob("*.png"))}
    (ASSETS / "quality_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (ASSETS / "texte_pdf_extrait.txt").write_text("\n\n".join(f"PAGE {i+1}\n{t}" for i,t in enumerate(texts)), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-render", action="store_true", help="Générer le PDF sans contrôle PDFium (itération de mise en page)")
    args = parser.parse_args()
    before = protected_files()
    figures = audit()
    charts(*figures)
    diagrams()
    build_pdf()
    if not args.skip_render:
        quality_control(before)
    else:
        assert before == protected_files()


if __name__ == "__main__":
    main()
