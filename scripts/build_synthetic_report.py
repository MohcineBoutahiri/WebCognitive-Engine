"""Génération documentaire seule : Markdown -> PDF A4 (15 pages maximum).

Lit les preuves archivées ; ne charge ni modèle ni client ChromaDB.
Commande : python scripts/build_synthetic_report.py
"""
from pathlib import Path
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from PIL import Image as PILImage, ImageDraw
import pdfplumber
import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, Image, KeepTogether, LongTable,
    PageBreak, PageTemplate, Paragraph, Spacer, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "synthese_assets"
PROOF = ROOT / "reports/synthese_20261130"
SOURCE = DOCS / "RAPPORT_FINAL_SYNTHETIQUE_WEBCOGNITIVE.md"
PDF = SOURCE.with_suffix(".pdf")
NAVY = "#193b5a"
BLUE = "#246bab"
GRAY = "#687b8d"
PAGE_W, PAGE_H = A4
MARGIN = 2.0 * 72 / 2.54
WIDTH = PAGE_W - 2 * MARGIN


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def facts():
    """Relit les compteurs et schémas de preuve sans ouvrir la base."""
    documents = [read_json(p) for p in (ROOT / "data/processed").rglob("*.json")]
    formats = {key: sum(d["format"].lower() == key.lower() for d in documents)
               for key in ["PDF", "HTML", "DOCX", "TXT"]}
    configs = {}
    for path in sorted((ROOT / "data/vectorized").glob("size_*")):
        with (path / "chunks.jsonl").open(encoding="utf-8") as stream:
            configs[path.name] = sum(bool(line.strip()) for line in stream)
    manifest = read_json(ROOT / "data/vectorized/size_500_overlap_100/manifest.json")
    suite = ET.parse(ROOT / "reports/kpi_vectors_20261126/pytest_final.xml").getroot().find("testsuite")
    browser = read_json(ROOT / "reports/kpi_vectors_20261126/browser_validation.json")
    comparison = read_json(ROOT / "reports/rag_quality_20261115/comparison.json")
    result = {"documents": len(documents), "formats": formats,
              "characters": sum(d["nombre_caracteres"] for d in documents),
              "configurations": configs, "dimension": manifest["dimension"],
              "pytest": suite.attrib, "stats": browser["stats"],
              "rag_before": comparison["before"], "rag_after": comparison["after"]}
    # Le texte de ce rapport décrit un état précis. Refuser un PDF devenu faux.
    assert result["documents"] == 30 and result["characters"] == 894958
    assert formats == {"PDF": 12, "HTML": 11, "DOCX": 4, "TXT": 3}
    assert list(configs.values()) == [4526, 2768, 1672]
    assert manifest["dimension"] == 384 and manifest["chunks"] == 2768
    assert suite.attrib["tests"] == "332"
    assert all(suite.attrib[k] == "0" for k in ("errors", "failures", "skipped"))
    assert browser["stats"]["vectors"] == 2768 and browser["stats"]["state"] == "complete"
    assert browser["stats"]["collection"] == "webcognitive_500_100"
    assert comparison["before"]["satisfaisante"] == 3
    assert comparison["after"]["satisfaisante"] == 13
    assert comparison["after"]["partielle"] == 3
    (PROOF / "verified_facts_report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def prepare_figures(data):
    ASSETS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "svg.fonttype": "none"})
    copied = {}
    def save(fig, name):
        fig.tight_layout(pad=1.1)
        for ext in ("png", "svg"):
            fig.savefig(ASSETS / f"{name}.{ext}", dpi=220, bbox_inches="tight", facecolor="white")
        plt.close(fig)

    def box(ax, x, y, w, h, text, size=12):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.005,rounding_size=0.008",
                                   facecolor="#edf3f9", edgecolor=BLUE, linewidth=1))
        ax.text(x+w/2, y+h/2, text, ha="center", va="center", fontsize=size, color=NAVY)

    def arrow(ax, a, b, both=False):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<->" if both else "->",
                                    mutation_scale=12, color=BLUE, linewidth=1.1))

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    for x, label in zip([.02, .22, .42, .62, .82],
                        ["PDF / HTML\nDOCX / TXT", "Extraction\nJSON nettoyé", "Chunks\net positions", "Embeddings\nlocaux", "ChromaDB\npersistant"]):
        box(ax, x, .79, .16, .14, label)
    for x in [.18, .38, .58, .78]:
        arrow(ax, (x+.005, .86), (x+.035, .86))
    ax.text(.02, .97, "PRÉPARATION DOCUMENTAIRE", fontsize=11, color=GRAY, weight="bold")
    middle = [("Streamlit\nquestion", .02), ("FastAPI\n/ask", .28),
              ("Recherche\net contexte", .54), ("Ollama\nchoix des IDs", .80)]
    for label, x in middle:
        box(ax, x, .43, .18, .15, label)
    for x in [.20, .46, .72]:
        arrow(ax, (x+.005, .505), (x+.075, .505), both=True)
    arrow(ax, (.90, .785), (.64, .585))
    ax.text(.02, .65, "CONSULTATION ET RAG — texte et citations contrôlés avant affichage", fontsize=10.5, color=GRAY)
    for label, x in [("JSON et chunks\nexistants", .02), ("Pandas\nAPI /analytics", .28),
                     ("Dashboard Plotly\net exports CSV", .54), ("Chroma via /stats\ncompteur vérifié", .80)]:
        box(ax, x, .07, .18, .15, label, size=11.5)
    arrow(ax, (.205, .145), (.275, .145))
    arrow(ax, (.465, .145), (.535, .145))
    arrow(ax, (.795, .145), (.725, .145))
    ax.text(.02, .29, "VOIE ANALYTIQUE — aucune ouverture de ChromaDB depuis Streamlit", fontsize=10.5, color=GRAY)
    save(fig, "architecture")

    def strip(name, labels):
        fig, ax = plt.subplots(figsize=(12, 2.2))
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        count = len(labels); step = .98/count; w = step-.025
        for index, label in enumerate(labels):
            x = .01+index*step
            box(ax, x, .25, w, .5, label, size=14)
            if index < count-1:
                arrow(ax, (x+w+.003, .5), (x+step-.003, .5))
        save(fig, name)
    strip("ingestion", ["Document brut\nconservé", "Extracteur Python\nselon le format",
                        "Texte nettoyé\net avertissements", "JSON\navec provenance"])
    strip("rag", ["Question\nfrançaise", "Recherche\nhybride", "Contexte\nborné", "Ollama\nchoisit les IDs",
                  "Validation\ntexte / sources", "Réponse citée\nou abstention"])
    for name in ["architecture", "ingestion", "rag", "formats", "configurations", "qualite_rag"]:
        copied[name] = {"generated_by": "scripts/build_synthetic_report.py",
                        "basis": "Code et preuves locales ; schéma ou graphique documentaire"}

    fig, ax = plt.subplots(figsize=(8, 3.5))
    bars = ax.bar(list(data["formats"]), list(data["formats"].values()), color=[BLUE, NAVY, GRAY, "#9aabba"], width=.56)
    ax.bar_label(bars, padding=4, fontsize=12)
    ax.set_ylim(0, 14); ax.set_ylabel("Nombre de documents"); ax.set_yticks([0, 3, 6, 9, 12])
    ax.grid(axis="y", alpha=.15); ax.set_axisbelow(True)
    save(fig, "formats")

    fig, ax = plt.subplots(figsize=(8, 3.2))
    values = list(data["configurations"].values())
    bars = ax.bar(["300 / 60", "500 / 100", "800 / 160"], values,
                  color=[GRAY, BLUE, "#9aabba"], width=.55)
    ax.bar_label(bars, padding=4, fontsize=12); ax.set_ylim(0, 5200)
    ax.set_xlabel("Taille / chevauchement en caractères"); ax.set_ylabel("Nombre de chunks")
    ax.grid(axis="y", alpha=.15); ax.set_axisbelow(True)
    save(fig, "configurations")

    fig, ax = plt.subplots(figsize=(8, 2.7))
    keys = ["satisfaisante", "partielle", "inadéquate", "refus sur question documentée"]
    labels = ["Satisfaisantes", "Partielles", "Inadéquates", "Refus injustifiés"]
    before = [data["rag_before"].get(k, 0) for k in keys]
    after = [data["rag_after"].get(k, 0) for k in keys]
    x = list(range(4))
    a = ax.bar([n-.19 for n in x], before, .36, color="#9aabba", label="Avant")
    b = ax.bar([n+.19 for n in x], after, .36, color=BLUE, label="Après")
    ax.bar_label(a, padding=2); ax.bar_label(b, padding=2)
    ax.set_xticks(x, labels); ax.set_ylim(0, 15); ax.set_yticks([0, 4, 8, 12, 16])
    ax.set_ylabel("Réponses / 16"); ax.legend(frameon=False, ncol=2)
    ax.grid(axis="y", alpha=.15); ax.set_axisbelow(True)
    save(fig, "qualite_rag")

    for capture in ["report_assets/screenshots/swagger.png", "ui_ux_assets/03_reponse_citations.png",
                    "ui_ux_assets/04_source_pdf_ouverte.png", "kpi_vectors_assets/vecteurs_indexes_corrige.png"]:
        p = DOCS / capture
        copied[capture] = {"path": str(p.relative_to(ROOT)),
                           "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    (ASSETS / "provenance.json").write_text(json.dumps(copied, ensure_ascii=False, indent=2), encoding="utf-8")


def fonts():
    folder = Path("C:/Windows/Fonts")
    files = {"ReportTimes": "times.ttf", "ReportTimes-Bold": "timesbd.ttf",
             "ReportTimes-Italic": "timesi.ttf", "ReportTimes-BoldItalic": "timesbi.ttf"}
    for name, file in files.items():
        if not (folder / file).is_file():
            raise FileNotFoundError("Times New Roman requis pour cette mise en page : " + str(folder / file))
        pdfmetrics.registerFont(TTFont(name, str(folder / file)))
    pdfmetrics.registerFontFamily("ReportTimes", normal="ReportTimes", bold="ReportTimes-Bold",
                                 italic="ReportTimes-Italic", boldItalic="ReportTimes-BoldItalic")


def inline(text):
    """Petit sous-ensemble Markdown ; échappe le contenu avant les balises PDF."""
    links = []
    def mark(match):
        links.append((match.group(1), match.group(2)))
        return f"LINKTOKEN{len(links)-1}END"
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", mark, text)
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r'<font color="#244b6a">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    for i, (label, target) in enumerate(links):
        label = html.escape(label)
        value = (f'<link href="{html.escape(target, quote=True)}" color="{BLUE}">{label}</link>'
                 if target.startswith("https://") else label)
        text = text.replace(f"LINKTOKEN{i}END", value)
    return text


class Marker(Flowable):
    def __init__(self, number):
        super().__init__(); self.number = number; self.width = self.height = 0
    def draw(self):
        pass


class ReportDocument(BaseDocTemplate):
    def beforeDocument(self):
        self.headings, self.markers = [], []
    def afterFlowable(self, item):
        if isinstance(item, Marker):
            self.markers.append({"expected": item.number, "actual": self.page})
        if isinstance(item, Paragraph) and getattr(item, "report_key", None):
            text = item.getPlainText()
            level = 1 if item.style.name == "subheading" else 0
            self.canv.bookmarkPage(item.report_key)
            self.canv.addOutlineEntry(text, item.report_key, level, False)
            self.headings.append({"title": text, "page": self.page,
                                  "key": item.report_key, "toc": item.report_toc})
            if item.report_toc:
                self.notify("TOCEntry", (0, text, self.page, item.report_key))


def build_pdf():
    fonts()
    styles = {
        "body": ParagraphStyle("body", fontName="ReportTimes", fontSize=11, leading=13.2,
                               spaceAfter=7, alignment=4),
        "heading": ParagraphStyle("heading", fontName="ReportTimes-Bold", fontSize=16, leading=19,
                                  textColor=colors.HexColor(NAVY), spaceAfter=12, keepWithNext=True),
        "subheading": ParagraphStyle("subheading", fontName="ReportTimes-Bold", fontSize=12.5,
                                     leading=15, textColor=colors.HexColor(NAVY), spaceBefore=8,
                                     spaceAfter=7, keepWithNext=True),
        "caption": ParagraphStyle("caption", fontName="ReportTimes-Italic", fontSize=9, leading=10.8,
                                  textColor=colors.HexColor("#485c70"), spaceBefore=4, spaceAfter=9),
        "cell": ParagraphStyle("cell", fontName="ReportTimes", fontSize=10, leading=12),
        "th": ParagraphStyle("th", fontName="ReportTimes-Bold", fontSize=10, leading=12,
                             textColor=colors.white),
        "quote": ParagraphStyle("quote", fontName="ReportTimes", fontSize=10.5, leading=12.6,
                                leftIndent=10, rightIndent=6, spaceAfter=5,
                                backColor=colors.HexColor("#f0f4f8"), borderPadding=5),
        "cover": ParagraphStyle("cover", fontName="ReportTimes-Bold", fontSize=25, leading=30,
                                alignment=1, textColor=colors.HexColor(NAVY), spaceAfter=22),
        "cover_sub": ParagraphStyle("cover_sub", fontName="ReportTimes-Bold", fontSize=16, leading=21,
                                    alignment=1, spaceAfter=25),
        "cover_text": ParagraphStyle("cover_text", fontName="ReportTimes", fontSize=12, leading=18,
                                     alignment=1, spaceAfter=11),
        "reference": ParagraphStyle("reference", fontName="ReportTimes", fontSize=9.5, leading=11.4,
                                    spaceAfter=5),
    }
    def par(text, style="body"):
        return Paragraph(inline(text), styles[style])
    def page(canvas, doc):
        if doc.page > 1:
            canvas.saveState()
            canvas.setFillColor(colors.HexColor(GRAY)); canvas.setStrokeColor(colors.HexColor("#d9e2ec"))
            canvas.setFont("ReportTimes", 8.5)
            canvas.drawString(MARGIN, PAGE_H-32, "WebCognitive Engine · Rapport final synthétique")
            canvas.line(MARGIN, PAGE_H-39, PAGE_W-MARGIN, PAGE_H-39)
            canvas.drawRightString(PAGE_W-MARGIN, 27, str(doc.page))
            canvas.restoreState()
    document = ReportDocument(str(PDF), pagesize=A4, title="WebCognitive Engine — Rapport final synthétique",
                              author="À compléter", leftMargin=MARGIN, rightMargin=MARGIN,
                              topMargin=MARGIN, bottomMargin=MARGIN)
    document.addPageTemplates(PageTemplate(id="main", frames=[Frame(
        MARGIN, MARGIN, WIDTH, PAGE_H-2*MARGIN, leftPadding=0, rightPadding=0,
        topPadding=0, bottomPadding=0)], onPage=page))
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    story = [Marker(1), Spacer(1, 80)]
    i = 0; part = 1; heading_index = 0; capture_paths = []
    maximum = {"architecture.png": 240, "formats.png": 215, "ingestion.png": 125,
               "configurations.png": 200, "rag.png": 125, "qualite_rag.png": 130,
               "swagger.png": 330, "04_source_pdf_ouverte.png": 300,
               "03_reponse_citations.png": 330, "vecteurs_indexes_corrige.png": 330}
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith('<a id='):
            i += 1; continue
        if line == "<!-- page -->":
            part += 1; story.extend([PageBreak(), Marker(part)]); i += 1; continue
        if line == "<!-- toc:start -->":
            toc = TableOfContents()
            toc.levelStyles = [ParagraphStyle("toc", fontName="ReportTimes", fontSize=10.5, leading=16)]
            toc.dotsMinLevel = 0
            story.extend([Spacer(1, 6), toc, Spacer(1, 10)])
            while lines[i].strip() != "<!-- toc:end -->":
                i += 1
            i += 1; continue
        if line.startswith("# "):
            story.append(par(line[2:], "cover")); i += 1; continue
        if line.startswith(("## ", "### ")):
            sub = line.startswith("### ")
            title = line[4:] if sub else line[3:]
            item = par(title, "subheading" if sub else "heading")
            # Sous-titres internes sans numéro : hors sommaire, mais vrais titres.
            numbered = bool(re.match(r"\d+\.", title))
            if not sub or numbered:
                heading_index += 1
                item.report_key = f"heading-{heading_index}"
                item.report_toc = numbered
            story.append(item); i += 1; continue
        if line.startswith("!["):
            match = re.match(r"!\[([^]]*)\]\(([^)]+)\)", line)
            path = (DOCS / match[2]).resolve()
            with PILImage.open(path) as image:
                w, h = image.size
            scale = min(WIDTH/w, maximum.get(path.name, 220)/h)
            item = Image(str(path), width=w*scale, height=h*scale)
            item.hAlign = "CENTER"
            # Garder la légende avec l'image en un seul bloc.
            j = i+1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].startswith("*Figure "):
                story.append(KeepTogether([item, par(lines[j].strip().strip("*"), "caption")]))
                i = j+1
            else:
                story.append(item); i += 1
            capture_paths.append(str(path.relative_to(ROOT)))
            continue
        if line.startswith("| "):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            n = len(rows[0]); widths = [WIDTH*.35, WIDTH*.65] if n == 2 else [WIDTH/n]*n
            grid = [[par(c, "th" if r == 0 else "cell") for c in row] for r, row in enumerate(rows)]
            table = LongTable(grid, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("INNERGRID", (0, 0), (-1, -1), .3, colors.HexColor("#d4dee8")),
                ("BOX", (0, 0), (-1, -1), .4, colors.HexColor("#b5c5d4")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            story.extend([table, Spacer(1, 9)]); continue
        if line.startswith("*Tableau "):
            caption = par(line.strip("*"), "caption")
            caption.keepWithNext = True
            story.append(caption); i += 1; continue
        if line.startswith(">"):
            if line == ">":
                i += 1; continue
            quoted = [line[1:].strip()]; i += 1
            while i < len(lines) and lines[i].startswith(">") and lines[i] != ">":
                quoted.append(lines[i][1:].strip()); i += 1
            story.append(par(" ".join(quoted), "quote")); continue
        paragraph = [line]; i += 1
        while (i < len(lines) and lines[i].strip()
               and not lines[i].startswith(("#", "|", "![", ">", "<!--", "<a "))):
            if re.match(r"\d+\. ", lines[i]):
                break
            paragraph.append(lines[i].strip()); i += 1
        text = " ".join(paragraph)
        chosen = "body"
        if part == 1:
            chosen = "cover_sub" if text.startswith("**Du corpus") else "cover_text"
        if part == 15 and (re.match(r"\d+\. ", text) or text.startswith("Documentations officielles")):
            chosen = "reference"
        story.append(par(text, chosen))
    assert part == 15, f"Le source doit décrire 15 pages, trouvé : {part}"
    document.multiBuild(story)
    layout = {"pages": document.page, "headings": document.headings,
              "markers": document.markers, "images": capture_paths,
              "font": "Times New Roman", "body_pt": 11, "leading": 13.2,
              "margins_cm": 2, "date": "2026-11-30"}
    (PROOF / "pdf_layout.json").write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")
    assert document.page <= 15, f"PDF trop long : {document.page} pages ; modifier le contenu, pas les marges."
    assert all(m["expected"] == m["actual"] for m in document.markers), document.markers
    return layout


def verify(layout):
    source = SOURCE.read_text(encoding="utf-8")
    assert len(re.findall(r"^# ", source, re.M)) == 1
    for target in re.findall(r"!?\[[^]]*\]\(([^)]+)\)", source):
        if target.startswith("#"):
            assert f'id="{target[1:]}"' in source, target
        elif not target.startswith("https://"):
            assert (DOCS / target).exists(), target
    archived = (DOCS / "comparaison_qualite_rag.md").read_text(encoding="utf-8")
    archived = archived.split("## addition_13 ")[1].split("\n## ")[0]
    quoted = " ".join(l[1:].strip() for l in source.splitlines() if l.startswith(">"))
    reference = " ".join(l[1:].strip() for l in archived.splitlines() if l.startswith(">"))
    assert quoted == reference, "La réponse de prévention doit rester exacte et complète."
    normal = lambda text: " ".join(text.split())
    bounds = []; text_pages = []
    with pdfplumber.open(PDF) as pdf:
        assert len(pdf.pages) == 15
        for i, page in enumerate(pdf.pages):
            text_pages.append(page.extract_text() or "")
            assert abs(page.width-PAGE_W) < 1 and abs(page.height-PAGE_H) < 1
            for char in page.chars:
                if char["text"].strip() and 48 < char["top"] < PAGE_H-48:
                    if char["x0"] < MARGIN-1 or char["x1"] > PAGE_W-MARGIN+1:
                        bounds.append({"page": i+1, "text": char["text"]})
        assert not bounds, bounds[:10]
        assert all(len(t) > 100 for t in text_pages), "Page vide ou anormalement courte"
        for h in layout["headings"]:
            assert normal(h["title"]) in normal(text_pages[h["page"]-1]), h
            if h["toc"]:
                rows = [r for r in text_pages[1].splitlines() if r.startswith(h["title"])]
                assert len(rows) == 1 and rows[0].rstrip().endswith(" "+str(h["page"])), h
        assert len(pdf.pages[1].annots or []) >= sum(h["toc"] for h in layout["headings"])
        for i in range(1, 15):
            assert text_pages[i].strip().splitlines()[-1] == str(i+1), f"Pied de page {i+1}"
        assert "Étudiant : À compléter" in text_pages[0]
        (PROOF / "pdf_text.txt").write_text("\n\n".join(
            f"PAGE {i+1}\n{t}" for i, t in enumerate(text_pages)), encoding="utf-8")
    raster = PROOF / "rendered"
    raster.mkdir(exist_ok=True)
    pdf = pdfium.PdfDocument(PDF)
    thumbs = []
    for i in range(len(pdf)):
        rendered = pdf[i].render(scale=1.5).to_pil().convert("RGB")
        rendered.save(raster / f"page_{i+1:02}.png")
        rendered.thumbnail((280, 397))
        tile = PILImage.new("RGB", (300, 425), "#ededed")
        tile.paste(rendered, ((300-rendered.width)//2, 0))
        ImageDraw.Draw(tile).text((10, 405), str(i+1), fill="black")
        thumbs.append(tile)
    for start in range(0, 15, 6):
        sheet = PILImage.new("RGB", (900, 850), "white")
        for j, tile in enumerate(thumbs[start:start+6]):
            sheet.paste(tile, ((j%3)*300, (j//3)*425))
        sheet.save(raster / f"planche_{start//6+1}.png")
    before_path = PROOF / "protected_before.json"
    protected = read_json(before_path) if before_path.exists() else {}
    changed = [p for p, sha in protected.items()
               if not (ROOT/p).is_file() or hashlib.sha256((ROOT/p).read_bytes()).hexdigest() != sha]
    assert not changed, changed
    summary = {"pages": 15, "figures": len(layout["images"]), "tables": 4,
               "toc_entries_verified": sum(h["toc"] for h in layout["headings"]),
               "bookmarks": len(list(pdf.get_toc())), "all_pages_rendered": True,
               "margin_findings": 0, "protected_files_unchanged": len(protected),
               "application_tests_rerun": False,
               "sha256": hashlib.sha256(PDF.read_bytes()).hexdigest()}
    (PROOF / "quality_check.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main():
    PROOF.mkdir(parents=True, exist_ok=True)
    data = facts()
    prepare_figures(data)
    layout = build_pdf()
    print(json.dumps(verify(layout), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
