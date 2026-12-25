"""Small invented PDFs, drawn for one case each."""

from __future__ import annotations

import pymupdf

SIZE = 10
SENTENCE = "Every value printed on this page was invented to test how Aplomb reads a table."


class Page:
    """Text and rules placed by hand on one page."""

    def __init__(self) -> None:
        self.pdf = pymupdf.open()
        self.page = self.pdf.new_page()
        self.write(72, 72, "1 Results", bold=True)
        self.write(72, 100, SENTENCE)

    def write(self, x: float, y: float, text: str, size: float = SIZE, bold: bool = False) -> None:
        self.page.insert_text((x, y), text, fontsize=size, fontname="hebo" if bold else "helv")

    def rule(self, y: float, left: float = 100, right: float = 400) -> None:
        self.page.draw_line((left, y), (right, y), width=0.4)

    def row(self, y: float, *cells: str, xs: tuple[int, ...] = (105, 220, 300)) -> None:
        for x, cell in zip(xs, cells, strict=False):
            if cell:
                self.write(x, y, cell)

    def table(self, top: float, rows: list[tuple[str, ...]], closed: bool = True) -> float:
        """Header, rule, then rows. Return the bottom."""
        if closed:
            self.rule(top)
        self.row(top + 14, *rows[0])
        self.rule(top + 19)
        for i, row in enumerate(rows[1:]):
            self.row(top + 33 + 14 * i, *row)
        bottom = top + 38 + 14 * (len(rows) - 2)
        if closed:
            self.rule(bottom)
        return bottom
