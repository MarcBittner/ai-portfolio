"""Words with positions, grouped into visual lines and cells."""

import io
import re
from dataclasses import dataclass

import pdfplumber

NUMBER = re.compile(r"^\(?-?\$?\d[\d,]*(\.\d+)?\)?%?$")


@dataclass
class Cell:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float

    @property
    def numeric(self) -> bool:
        return bool(NUMBER.match(self.text)) or bool(re.match(r"^(Q[1-4]|FY)( ?\d{4})?$", self.text))

    @property
    def box(self) -> list[float]:
        return [round(self.x0, 1), round(self.top, 1), round(self.x1, 1), round(self.bottom, 1)]


@dataclass
class Line:
    page: int
    cells: list[Cell]
    size: float
    bold: bool
    top: float
    gap: float
    left: float
    page_width: float

    @property
    def text(self) -> str:
        return " ".join(c.text for c in self.cells)


class TooLarge(ValueError):
    pass


def read_lines(pdf: bytes, max_pages: int = 8, max_words: int = 6000) -> list[Line]:
    out: list[Line] = []
    total = 0
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        if len(doc.pages) > max_pages:
            raise TooLarge(f"more than {max_pages} pages")
        for number, page in enumerate(doc.pages, 1):
            words = page.extract_words(extra_attrs=["fontname", "size"], use_text_flow=False, keep_blank_chars=False)
            total += len(words)
            if total > max_words:
                raise TooLarge(f"more than {max_words} words")
            rows: list[list[dict]] = []
            for w in sorted(words, key=lambda w: (w["bottom"], w["x0"])):
                if rows and abs(w["bottom"] - rows[-1][0]["bottom"]) <= 2.5:
                    rows[-1].append(w)
                else:
                    rows.append([w])
            previous = 0.0
            for row in rows:
                row.sort(key=lambda w: w["x0"])
                cells: list[Cell] = []
                for w in row:
                    size = w["size"]
                    joins = cells and w["x0"] - cells[-1].x1 < size * 0.9 and not (NUMBER.match(w["text"]) and
                                                                                  NUMBER.match(cells[-1].text.split()[-1])
                                                                                  and w["x0"] - cells[-1].x1 > size * 0.6)
                    if joins:
                        c = cells[-1]
                        c.text += " " + w["text"]
                        c.x1 = w["x1"]
                        c.top, c.bottom = min(c.top, w["top"]), max(c.bottom, w["bottom"])
                    else:
                        cells.append(Cell(w["text"], w["x0"], w["x1"], w["top"], w["bottom"]))
                top = min(w["top"] for w in row)
                out.append(Line(number, cells, max(w["size"] for w in row), all("Bold" in w["fontname"] for w in row), top,
                                top - previous, cells[0].x0, float(page.width)))
                previous = top
    return out
