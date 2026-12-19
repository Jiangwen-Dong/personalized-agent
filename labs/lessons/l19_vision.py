"""A tiny transparent OCR baseline for a synthetic fixed-layout results table."""

from dataclasses import asdict, dataclass


# Five rows per digit. Each row is a three-bit horizontal scanline.
GLYPHS = (
    (7, 5, 5, 5, 7), (2, 6, 2, 2, 7), (7, 1, 7, 4, 7), (7, 1, 7, 1, 7), (5, 5, 7, 1, 1),
    (7, 4, 7, 1, 7), (7, 4, 7, 5, 7), (7, 1, 1, 1, 1), (7, 5, 7, 5, 7), (7, 5, 7, 1, 7),
)
TABLE = ((83, 12), (75, 24))
LAYOUT = (("training", "pilot"), ("%", "runs"))


@dataclass(frozen=True)
class Cell:
    source: str
    page: int
    row: str
    units: str
    value: int


def raster(table):
    pixels = [[0] * 20 for _ in range(14)]
    for r, row in enumerate(table):
        for col, value in enumerate(row):
            for k, digit in enumerate(f"{value:02}"):
                for y, bits in enumerate(GLYPHS[int(digit)]):
                    for x in range(3):
                        pixels[r * 7 + y][col * 10 + 4 * k + x] = (bits >> (2 - x)) & 1
    return pixels


def extract(pixels, row, col):
    digits = []
    for start in (col * 10, col * 10 + 4):
        scan = tuple(sum(pixels[y][start + x] << (2 - x) for x in range(3))
                     for y in range(7 * row, 7 * row + 5))
        if scan not in GLYPHS:
            return None
        digits.append(GLYPHS.index(scan))
    return digits[0] * 10 + digits[1]


def read(pixels, row, col):
    rows, units = LAYOUT
    value = extract(pixels, row, col)
    return Cell("paper-1", 3, rows[row], units[col], value) if value is not None else None


def experiment():
    pixels = raster(TABLE)
    target = Cell("paper-1", 3, "pilot", "%", 75)
    clean = read(pixels, 1, 0)
    wrong_column = read(pixels, 1, 1)
    text = Cell("paper-1", 3, LAYOUT[0][1], LAYOUT[1][0], TABLE[1][0])
    correct = sum(extract(pixels, r, c) == TABLE[r][c] for r in range(2) for c in range(2))
    pixels[7][1] ^= 1
    return {"text_correct": text == target, "bitmap_correct": clean == target, "clean_cells": correct,
            "layout_error": asdict(wrong_column), "layout_pass": wrong_column == target,
            "corruption_detected": read(pixels, 1, 0) is None,
            "corrupt_raster": ["".join("#" if p else "." for p in row) for row in pixels]}


def check(data):
    if not data["bitmap_correct"] or not data["text_correct"] or data["clean_cells"] != 4:
        raise AssertionError("Check raster indexing and units.")
    if data["layout_pass"] or not data["corruption_detected"]:
        raise AssertionError("Separate a wrong cell from a damaged glyph.")
