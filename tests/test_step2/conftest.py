"""Petits documents indépendants du corpus pour les tests unitaires."""

from pathlib import Path
import pytest
from docx import Document
from docx.oxml import OxmlElement


def write_pdf(path: Path, texts: list[str]) -> Path:
    """Construit un PDF minimal sans dépendance de génération supplémentaire."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    for text in texts:
        page_id = len(objects) + 1
        stream_id = page_id + 1
        kids.append(f"{page_id} 0 R")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> /Contents {stream_id} 0 R >>".encode())
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode()
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    path.write_bytes(data)
    return path


@pytest.fixture
def pdf_factory():
    return write_pdf


@pytest.fixture
def docx_factory():
    def create(path):
        document = Document()
        document.add_paragraph("Paragraphe classique")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Cellule A"
        table.cell(0, 1).text = "Cellule B"
        paragraph = document.add_paragraph()
        run = paragraph.add_run()
        box = OxmlElement("w:txbxContent")
        p, r, t = (OxmlElement(tag) for tag in ("w:p", "w:r", "w:t"))
        t.text = "Contenu zone dessin"
        r.append(t)
        p.append(r)
        box.append(p)
        run._r.append(box)
        document.save(path)
        return path
    return create
