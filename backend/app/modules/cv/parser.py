"""Extraction du texte brut d'un CV : PDF, DOCX, ODT (CDCF 4.1.5)."""
from __future__ import annotations

import io
import re

SUPPORTED = {".pdf": "PDF", ".docx": "DOCX", ".odt": "ODT"}


class CVParseError(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED:
        raise CVParseError("Format non pris en charge : utilise un fichier PDF, DOCX ou ODT")
    try:
        if ext == ".pdf":
            text = _pdf(data)
        elif ext == ".docx":
            text = _docx(data)
        else:
            text = _odt(data)
    except CVParseError:
        raise
    except Exception as e:
        raise CVParseError(f"Fichier illisible ou corrompu ({type(e).__name__})") from e
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    if len(text) < 50:
        raise CVParseError("Aucun texte détecté. Si ton CV est une image scannée, exporte-le en PDF texte depuis Word/Canva.")
    return text


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as e:
            raise CVParseError("PDF protégé par mot de passe") from e
    return "\n".join((page.extract_text() or "") for page in reader.pages[:10])


def _docx(data: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:  # beaucoup de CV Word sont construits en tableaux
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells if c.text.strip()))
    return "\n".join(parts)


def _odt(data: bytes) -> str:
    from odf import teletype
    from odf import text as odf_text
    from odf.opendocument import load
    doc = load(io.BytesIO(data))
    return "\n".join(teletype.extractText(p) for p in doc.getElementsByType(odf_text.P))
