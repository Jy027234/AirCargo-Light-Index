"""File parser service — extract text from PDF / Word / Excel / CSV / TXT.

Optimizations:
- Async wrapper for non-blocking parsing
- Excel: read_only + data_only + row/char limits
- PDF: page limit to prevent huge files
- Smart text truncation for LLM context window
"""
import asyncio
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import BinaryIO

# Thread pool for CPU-bound parsing tasks
_parser_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="parser")

# Limits
DEFAULT_MAX_ROWS = 500
DEFAULT_MAX_CHARS = 12000
DEFAULT_MAX_PAGES = 50


def parse_pdf(file: BinaryIO, max_pages: int = DEFAULT_MAX_PAGES) -> str:
    """Extract text from PDF with page limit."""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(file) as pdf:
            for i, page in enumerate(pdf.pages):
                if i >= max_pages:
                    text_parts.append(f"...[truncated after {max_pages} pages]")
                    break
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        return "\n".join(text_parts)
    except Exception:
        # Fallback to PyPDF2
        from PyPDF2 import PdfReader
        reader = PdfReader(file)
        pages_text = []
        for i, page in enumerate(reader.pages):
            if i >= max_pages:
                pages_text.append(f"...[truncated after {max_pages} pages]")
                break
            txt = page.extract_text()
            if txt:
                pages_text.append(txt)
        return "\n".join(pages_text)


def parse_word(file: BinaryIO) -> str:
    """Extract text from .docx including tables."""
    from docx import Document
    doc = Document(file)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    tables_text = []
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            tables_text.append(row_text)
    return "\n".join(paragraphs + tables_text)


def parse_doc(file: BinaryIO) -> str:
    """Parse old .doc format using docx2txt or binary fallback."""
    try:
        import docx2txt
        return docx2txt.process(file)
    except Exception:
        pass
    try:
        import subprocess
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as tmp:
            tmp.write(file.read())
            tmp_path = tmp.name
        result = subprocess.run(["antiword", tmp_path], capture_output=True, text=True)
        os.unlink(tmp_path)
        if result.returncode == 0:
            return result.stdout
    except Exception:
        pass
    # Ultimate fallback
    file.seek(0)
    raw = file.read()
    text = raw.decode("utf-8", errors="ignore")
    lines = [line.strip() for line in text.splitlines() if len(line.strip()) > 3]
    return "\n".join(lines[:500])


def parse_excel(
    file: BinaryIO,
    max_rows: int = DEFAULT_MAX_ROWS,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> str:
    """Extract text from Excel with row and char limits.

    Uses read_only=True and data_only=True for memory efficiency.
    """
    from openpyxl import load_workbook
    wb = load_workbook(file, read_only=True, data_only=True)
    lines = []
    char_count = 0

    for sheet in wb.worksheets:
        lines.append(f"Sheet: {sheet.title}")
        for i, row in enumerate(sheet.iter_rows(values_only=True)):
            if i >= max_rows:
                lines.append(f"...[truncated after {max_rows} rows]")
                break
            row_text = " | ".join(str(cell) if cell is not None else "" for cell in row)
            if char_count + len(row_text) > max_chars:
                lines.append("...[truncated due to length limit]")
                break
            lines.append(row_text)
            char_count += len(row_text)

    wb.close()
    return "\n".join(lines)


def parse_csv(file: BinaryIO) -> str:
    content = file.read().decode("utf-8", errors="ignore")
    reader = csv.reader(content.splitlines())
    lines = [" | ".join(row) for row in reader]
    return "\n".join(lines)


def parse_txt(file: BinaryIO) -> str:
    return file.read().decode("utf-8", errors="ignore")


def parse_file(file: BinaryIO, filename: str) -> str:
    """Dispatch to the correct parser based on file extension."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return parse_pdf(file)
    if ext == ".docx":
        return parse_word(file)
    if ext == ".doc":
        return parse_doc(file)
    if ext in (".xlsx", ".xls"):
        return parse_excel(file)
    if ext == ".csv":
        return parse_csv(file)
    if ext in (".txt", ".md", ".json"):
        return parse_txt(file)
    raise ValueError(f"Unsupported file type: {ext}")


# ---------------------------------------------------------------------------
# Async wrappers
# ---------------------------------------------------------------------------

async def parse_file_async(file: BinaryIO, filename: str) -> str:
    """Async wrapper that runs parse_file in a thread pool."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_parser_executor, parse_file, file, filename)


async def parse_pdf_async(file: BinaryIO, max_pages: int = DEFAULT_MAX_PAGES) -> str:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_parser_executor, parse_pdf, file, max_pages)


async def parse_excel_async(
    file: BinaryIO,
    max_rows: int = DEFAULT_MAX_ROWS,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> str:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(_parser_executor, parse_excel, file, max_rows, max_chars)
