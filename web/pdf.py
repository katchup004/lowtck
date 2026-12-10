"""Minimal PDF writer (standard library only).

Produces a plain, text-only PDF with the built-in Helvetica fonts (WinAnsi
encoding, so Portuguese accents work). Supports headings, paragraphs,
bullets, page breaks and a "Página n de N" footer.
"""

from __future__ import annotations

PAGE_W, PAGE_H = 595, 842  # A4 in points
MARGIN = 56
BOTTOM = 60
FOOTER_Y = 30


def _pdf_text(text: str) -> str:
    """Encode text as WinAnsi (cp1252) and escape it for a PDF string literal."""
    raw = text.encode("cp1252", errors="replace").decode("cp1252")
    return raw.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, size: float, width: float) -> list[str]:
    """Greedy word wrap. Helvetica averages about 0.5em per character."""
    max_chars = max(10, int(width / (size * 0.5)))
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        current = ""
        for word in paragraph.split():
            while len(word) > max_chars:  # very long tokens (URLs, code)
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:max_chars])
                word = word[max_chars:]
            candidate = word if not current else f"{current} {word}"
            if len(candidate) <= max_chars:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


class PdfDocument:
    def __init__(self):
        self.pages: list[list[str]] = []
        self._ops: list[str] = []
        self._y = PAGE_H - MARGIN
        self._new_page()

    # ----- layout -------------------------------------------------------
    def _new_page(self):
        self._ops = []
        self.pages.append(self._ops)
        self._y = PAGE_H - MARGIN

    def _ensure(self, height: float):
        if self._y - height < BOTTOM:
            self._new_page()

    def page_break(self):
        self._new_page()

    def space(self, points: float = 8):
        self._y -= points

    def rule(self):
        self._ensure(12)
        self._ops.append(f"0.75 w {MARGIN} {self._y - 4:.2f} m {PAGE_W - MARGIN} {self._y - 4:.2f} l S")
        self._y -= 14

    def title(self, text: str):
        self._write(text, "F2", 20, leading=26)

    def heading(self, text: str, size: float = 14):
        self.space(10)
        self._write(text, "F2", size, leading=size + 6)

    def paragraph(self, text: str, size: float = 10.5, font: str = "F1", indent: float = 0):
        self._write(text, font, size, leading=size * 1.45, indent=indent)

    def bullet(self, text: str, size: float = 10.5):
        self._write("•  " + text, "F1", size, leading=size * 1.45, indent=12)

    def _write(self, text: str, font: str, size: float, leading: float, indent: float = 0):
        width = PAGE_W - 2 * MARGIN - indent
        for line in _wrap(text, size, width):
            self._ensure(leading)
            if line:
                self._ops.append(
                    f"BT /{font} {size} Tf {MARGIN + indent:.2f} {self._y:.2f} Td ({_pdf_text(line)}) Tj ET"
                )
            self._y -= leading

    # ----- output -------------------------------------------------------
    def to_bytes(self) -> bytes:
        total = len(self.pages)
        streams: list[bytes] = []
        for i, ops in enumerate(self.pages, start=1):
            footer = f"BT /F1 8 Tf {MARGIN} {FOOTER_Y} Td ({_pdf_text(f'Página {i} de {total}')}) Tj ET"
            body = "\n".join(ops + [footer]).encode("cp1252", errors="replace")
            streams.append(body)

        # object layout: 1 catalog, 2 pages, 3 F1, 4 F2, then (page, content) pairs
        objects: dict[int, bytes] = {}
        page_ids = [5 + 2 * i for i in range(total)]
        objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {total} >>".encode()
        objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        objects[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        for i, pid in enumerate(page_ids):
            cid = pid + 1
            objects[pid] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>"
            ).encode()
            objects[cid] = (
                f"<< /Length {len(streams[i])} >>\nstream\n".encode() + streams[i] + b"\nendstream"
            )

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: dict[int, int] = {}
        for num in sorted(objects):
            offsets[num] = len(out)
            out += f"{num} 0 obj\n".encode() + objects[num] + b"\nendobj\n"
        xref_at = len(out)
        size = max(objects) + 1
        out += f"xref\n0 {size}\n".encode()
        out += b"0000000000 65535 f \n"
        for num in range(1, size):
            out += f"{offsets.get(num, 0):010d} 00000 {'n' if num in offsets else 'f'} \n".encode()
        out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
        return bytes(out)
