"""
Text extraction for all supported file types.
Each extractor returns: {text, rows, cols, structured}
"""
import re, io
import pandas as pd


def extract_xlsx(content: bytes) -> dict:
    try:
        df = pd.read_excel(io.BytesIO(content), engine="openpyxl")
        cols = [{"name": str(c), "dtype": str(df[c].dtype),
                 "samples": df[c].dropna().head(8).astype(str).tolist()} for c in df.columns]
        return {"text": df.to_string(max_rows=300), "rows": len(df), "cols": cols, "structured": True}
    except Exception as e:
        return {"text": "", "rows": 0, "cols": [], "structured": True, "error": str(e)}


def extract_csv(content: bytes) -> dict:
    try:
        raw = content.decode("utf-8", errors="replace")
        sep = "\t" if "\t" in raw[:500] else ","
        df = pd.read_csv(io.StringIO(raw), sep=sep)
        cols = [{"name": str(c), "dtype": str(df[c].dtype),
                 "samples": df[c].dropna().head(8).astype(str).tolist()} for c in df.columns]
        return {"text": df.to_string(max_rows=300), "rows": len(df), "cols": cols, "structured": True}
    except Exception as e:
        return {"text": raw[:5000], "rows": 0, "cols": [], "structured": True, "error": str(e)}


def extract_txt(content: bytes) -> dict:
    return {"text": content.decode("utf-8", errors="replace")[:15000], "rows": None, "cols": [], "structured": False}


def extract_docx(content: bytes) -> dict:
    try:
        from docx import Document
        doc = Document(io.BytesIO(content))
        return {"text": "\n".join(p.text for p in doc.paragraphs if p.text.strip())[:15000],
                "rows": None, "cols": [], "structured": False}
    except Exception as e:
        return {"text": "", "rows": None, "cols": [], "structured": False, "error": str(e)}


def extract_pdf(content: bytes) -> dict:
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(io.BytesIO(content))
        return {"text": "\n".join(p.extract_text() or "" for p in reader.pages[:30])[:15000],
                "rows": None, "cols": [], "structured": False}
    except Exception as e:
        return {"text": "", "rows": None, "cols": [], "structured": False, "error": str(e)}


EXTRACTORS = {
    ".xlsx": extract_xlsx, ".xls": extract_xlsx,
    ".csv": extract_csv, ".tsv": extract_csv,
    ".txt": extract_txt,
    ".docx": extract_docx,
    ".pdf": extract_pdf,
}
