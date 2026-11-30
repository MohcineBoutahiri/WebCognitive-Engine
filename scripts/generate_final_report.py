"""PDF final depuis son Markdown, avec rendu de toutes les pages et contrôle SHA."""
from datetime import datetime
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph
from reportlab.platypus.tableofcontents import TableOfContents
import generate_university_report as layout

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs/step8_assets"
SOURCE = ROOT / "docs/rapport_final_webcognitive.md"
PDF = ROOT / "docs/rapport_final_webcognitive.pdf"
REVIEW_REPORT = ROOT / "reports/step8/rag_review.json"
TEST_REPORT = ROOT / "reports/step8/release_pytest.xml"
REPORT_DATE = "13 novembre 2026"


class CompactContents(TableOfContents):
    """Maintient les vingt entrées et la note de lecture sur une page."""
    def __setattr__(self, name, value):
        if name == "levelStyles":
            for style in value:
                style.fontSize = 9.3
                style.leading = 13.2
                style.spaceBefore = 3
        super().__setattr__(name, value)


class FinalCover(Flowable):
    """Couverture finale ; aucun champ personnel n'est déduit."""
    def __init__(self, text, height):
        super().__init__()
        self.width, self.height, self.text = 168 * mm, height, text

    def draw(self):
        canvas = self.canv
        def text(value, y, size=12, color="#E2EDF2", bold=False):
            paragraph = Paragraph(layout.inline(value), ParagraphStyle("finalcover", fontName="Report-Bold" if bold else "Report", fontSize=size, leading=size*1.4, textColor=colors.HexColor(color)))
            _, height = paragraph.wrap(self.width, 180)
            paragraph.drawOn(canvas, 0, y-height)
        canvas.setFillColor(colors.HexColor("#3DB3B4"))
        canvas.rect(0, self.height-45, 75, 5, fill=1, stroke=0)
        text("RAPPORT FINAL DU PROJET UNIVERSITAIRE", self.height-76, 10)
        text("WebCognitive Engine", self.height-115, 30, bold=True)
        text("Du corpus multi-formats au moteur de recherche sémantique et analytique", self.height-182, 17)
        text("Les huit étapes — réalisation et validation", self.height-256, 16, bold=True)
        text("Rançongiciels et cybersécurité des organisations", self.height-308, 12)
        y = self.height-366
        for line in self.text.splitlines():
            if line.startswith(("Université", "Formation", "Module", "Étudiant", "Enseignant", "Année", "Date")):
                text(line, y, 10.5)
                y -= 28
        text("Résultats fondés sur les artefacts et tests locaux. Réserves explicites sur la complétude du RAG, l'installation neuve et l'accessibilité exhaustive.", 42, 8.5)


class FinalDocument(layout.ReportDocument):
    def __init__(self, filename):
        super().__init__(filename)
        self.title = "WebCognitive Engine — Rapport final du projet universitaire"
        self.subject = "Huit étapes, assistant documentaire local et analyse du corpus"

    def decorate(self, canvas, doc):
        canvas.saveState()
        if doc.page == 1:
            canvas.setFillColor(colors.HexColor(layout.NAVY))
            canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        else:
            canvas.setStrokeColor(colors.HexColor("#CBD7DE"))
            canvas.line(21*mm, A4[1]-16*mm, A4[0]-21*mm, A4[1]-16*mm)
            canvas.setFont("Report", 8)
            canvas.setFillColor(colors.HexColor(layout.GREY))
            canvas.drawString(21*mm, A4[1]-12.5*mm, "WEBCOGNITIVE ENGINE / RAPPORT FINAL")
            canvas.drawString(21*mm, 11*mm, "Étapes 1 à 8 · " + REPORT_DATE + " · preuves et réserves explicites")
        canvas.setFont("Report", 8)
        canvas.setFillColor(colors.white if doc.page == 1 else colors.HexColor(layout.GREY))
        canvas.drawRightString(A4[0]-21*mm, 11*mm, str(doc.page))
        canvas.restoreState()


def figures():
    """Graphiques issus des mesures présentes, pas de données de démonstration."""
    destination = ASSETS / "figures"
    destination.mkdir(parents=True, exist_ok=True)
    review = json.loads(REVIEW_REPORT.read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(8, 3.6), constrained_layout=True)
    values = review["human_review_summary"]
    labels = ["Satisfaisantes", "Partielles", "Inadéquates", "Refus documentés", "Négatifs abstention"]
    numbers = [values[k] for k in ("satisfaisante", "partielle", "inadéquate", "refus sur question documentée", "abstention attendue")]
    bars = ax.barh(labels[::-1], numbers[::-1], color=["#167B86", "#9A6E25", "#B34B4B", "#536572", "#167B86"][::-1])
    ax.bar_label(bars, padding=4)
    ax.set_xlim(0, 7)
    ax.set_xlabel("Nombre d'essais ; revue de 16 questions documentaires et 3 négatifs")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(destination / "recette_rag.png", dpi=180)
    plt.close(fig)
    root = ET.parse(TEST_REPORT).getroot()
    counts = {}
    for case in root.iter("testcase"):
        stage = case.attrib["classname"].split(".")[1]
        counts[stage] = counts.get(stage, 0)+1
    fig, ax = plt.subplots(figsize=(8, 3.3), constrained_layout=True)
    bars = ax.bar([s.replace("test_step", "Étape ") for s in sorted(counts)], [counts[s] for s in sorted(counts)], color="#167B86")
    ax.bar_label(bars, padding=3)
    ax.set_ylim(0, max(counts.values())+10)
    ax.set_ylabel("Tests collectés dans la campagne finale unique")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(destination / "tests_finaux.png", dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 4), constrained_layout=True)
    ax.set_xlim(0, 10); ax.set_ylim(0, 4); ax.axis("off")
    def box(x, y, w, text, color="#DAE9EC"):
        ax.add_patch(FancyBboxPatch((x,y), w,.65,boxstyle="round,pad=.08",fc=color,ec="#167B86"))
        ax.text(x+w/2,y+.325,text,ha="center",va="center",fontsize=10)
    for x,y,w,label in [(0.2,3,2,"30 originaux"),(3.1,3,2,"JSON + provenance"),(6.2,3,3.2,"Chunks + matrice existante"),(0.2,1.65,2,"Copie ChromaDB"),(3.1,1.65,2,"FastAPI + RAG"),(6.2,1.65,3.2,"Ollama : choix des extraits"),(3.1,.2,2,"Streamlit : chat"),(6.2,.2,3.2,"Pandas + Plotly : dashboard")]:
        box(x,y,w,label)
    for start,end in [((2.3,3.32),(3,3.32)),((5.2,3.32),(6.1,3.32)),((7.8,2.95),(1.2,2.4)),((2.3,1.97),(3,1.97)),((5.2,1.97),(6.1,1.97)),((4.1,1.55),(4.1,.95)),((7.8,2.95),(7.8,.95))]:
        ax.annotate("",end,start,arrowprops={"arrowstyle":"->","color":"#536572"})
    fig.savefig(destination / "architecture_finale.png", dpi=180)
    plt.close(fig)


def main():
    before = layout.protected_files()
    for folder in ("data", "rendered", "figures"):
        (ASSETS / folder).mkdir(parents=True, exist_ok=True)
    layout.ASSETS = ASSETS
    layout.DATA = ASSETS / "data"
    layout.SOURCE = SOURCE
    layout.PDF = PDF
    layout.Cover = FinalCover
    layout.ReportDocument = FinalDocument
    layout.TableOfContents = CompactContents
    figures()
    layout.build_pdf()
    with pdfplumber.open(layout.PDF) as pdf:
        texts = [page.extract_text() or "" for page in pdf.pages]
        assert 18 <= len(texts) <= 45
        assert all(len(text)>70 for text in texts)
        assert "Rançongiciels" in texts[0] and "À compléter" in texts[0]
        outside = []
        for index, page in enumerate(pdf.pages, 1):
            assert texts[index-1].rstrip().endswith(str(index))
            outside.extend({"page": index, "word": word["text"]} for word in page.extract_words()
                           if word["x0"]<15 or word["x1"]>A4[0]-15 or word["top"]<10 or word["bottom"]>A4[1]-10)
        assert not outside, outside
    document = pdfium.PdfDocument(str(layout.PDF))
    for index in range(len(document)):
        page = document[index]
        bitmap = page.render(scale=1.25)
        bitmap.to_pil().save(ASSETS / "rendered" / f"page_{index+1:02d}.png")
        bitmap.close(); page.close()
    document.close()
    for start in range(0,len(texts),12):
        sheet = Image.new("RGB",(1200,1305),"#CDD5DC")
        draw = ImageDraw.Draw(sheet)
        for offset,number in enumerate(range(start+1,min(start+12,len(texts))+1)):
            with Image.open(ASSETS / "rendered" / f"page_{number:02d}.png") as page:
                sheet.paste(ImageOps.contain(page,(285,410)),((offset%4)*300+7,(offset//4)*435+20))
            draw.text(((offset%4)*300+8,(offset//4)*435+4),f"Page {number}",fill="black")
        sheet.save(ASSETS / "rendered" / f"planche_{start//12+1}.png")
    assert before == layout.protected_files(), "Un fichier applicatif ou de données a changé"
    report = {"pages":len(texts),"rendered_pages":len(texts),"pagination_checked":True,"accents_checked":True,"outside_page":outside,"sha256":layout.digest(layout.PDF),"checked_at":datetime.now().astimezone().isoformat(),"protected_unchanged":len(before)}
    (ASSETS / "quality_check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (ASSETS / "texte_pdf_extrait.txt").write_text("\n\n".join(texts),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
