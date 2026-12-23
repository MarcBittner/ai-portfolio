"""One parser per document type. Each returns (parser name, [(page or sheet label, text)])."""
import io
import shutil
import subprocess
from html.parser import HTMLParser

import openpyxl
from PIL import Image
from pypdf import PdfReader

MAX_PAGES = 10
Image.MAX_IMAGE_PIXELS = 5_000_000


class ParseError(Exception):
    pass


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def _ocr(image) -> str:
    if not ocr_available():
        raise ParseError("scanned page and no OCR engine installed")
    buf = io.BytesIO()
    image.convert("L").save(buf, "PNG")
    out = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "6"], check=False, input=buf.getvalue(), capture_output=True, timeout=60)
    if out.returncode:
        raise ParseError("OCR failed")
    return out.stdout.decode("utf-8", "replace")


def _pdf(data: bytes, ocr: bool):
    reader = PdfReader(io.BytesIO(data), strict=True)
    if len(reader.pages) > MAX_PAGES:
        raise ParseError(f"more than {MAX_PAGES} pages")
    pages, scanned = [], False
    for n, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if not text.strip() and page.images:
            scanned = True
            text = _ocr(page.images[0].image) if ocr else ""
        pages.append((f"page {n}", text))
    return ("tesseract OCR" if scanned and ocr else "pypdf"), pages


def _xlsx(data: bytes):
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    pages = []
    for sheet in book.worksheets:
        rows = []
        for row in sheet.iter_rows(max_row=500, values_only=True):
            cells = [str(c).strip() for c in row if c not in (None, "")]
            if cells:
                line = " | ".join(cells)
                rows.append(line if line.endswith((".", "?")) else line + ".")
        pages.append((f"sheet {sheet.title}", "\n".join(rows)))
    return "openpyxl", pages


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


def _html(data: bytes):
    p = _Text()
    p.feed(data.decode("utf-8", "replace"))
    return "html.parser", [("web page", "\n".join(p.parts))]


def parse(name: str, data: bytes, ocr: bool = True):
    ext = name.rsplit(".", 1)[-1].lower()
    try:
        if ext == "pdf":
            parser, pages = _pdf(data, ocr)
        elif ext == "xlsx":
            parser, pages = _xlsx(data)
        elif ext in ("html", "htm"):
            parser, pages = _html(data)
        elif ext == "txt":
            parser, pages = "plain text", [("file", data.decode("utf-8", "replace"))]
        else:
            raise ParseError(f"unsupported type .{ext}")
    except ParseError:
        raise
    except Exception as e:  # a damaged file raises whatever the library happens to raise
        raise ParseError(f"cannot read file ({type(e).__name__})") from e
    if ocr and not any(t.strip() for _, t in pages):
        raise ParseError("no text found")
    return parser, pages
