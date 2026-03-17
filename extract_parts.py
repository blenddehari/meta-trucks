#!/usr/bin/env python3
"""
Meta Trucks Parts Extraction Pipeline
======================================
Extracts part data from PDF catalogs (VOLVO, MERCEDES, MAN, SCANIA)
into a SQLite database and JSON export.

Usage:
    python3 extract_parts.py

Outputs:
    parts.db       - SQLite database
    data/parts.json - JSON export
    images/        - Part thumbnail images
    extraction.log - Warnings and errors
"""

import sqlite3
import re
import json
import os
import subprocess
import tempfile
import logging
import math
from pathlib import Path

import pdfplumber
import fitz  # PyMuPDF
from PIL import Image

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
PDF_DIR = BASE_DIR / "pdf_files"
DB_PATH = BASE_DIR / "parts.db"
IMAGES_DIR = BASE_DIR / "images"
DATA_DIR = BASE_DIR / "data"
LOG_PATH = BASE_DIR / "extraction.log"

PDFS = {
    "VOLVO": PDF_DIR / "01-VOLVO.pdf",
    "MERCEDES": PDF_DIR / "02-MERCEDES.pdf",
    "MAN": PDF_DIR / "03-MAN.pdf",
    "SCANIA": PDF_DIR / "04-SCANIA.pdf",
}

# KAHVECI REF patterns per brand
KAHVECI_PATTERNS = {
    "VOLVO": re.compile(r"^12\.\d{4,6}$"),
    "MERCEDES": re.compile(r"^MB\d+\.\d+$"),
    "MAN": re.compile(r"^M\d{3}\.\d{4}$"),
    # SCANIA: OCR often misreads 'S' as '8', allow both; format: [S8]\d{2,3}\.\d{3,4}
    "SCANIA": re.compile(r"^[S8]\d{2,3}\.\d{3,5}$"),
}

# OEM REF: 7-15 digits, optionally followed by -SUFFIX
OEM_PATTERN = re.compile(r"^\d{7,15}(-[A-Z0-9]+)?$")

# Words that indicate material
MATERIAL_WORDS = {"Metal", "Plastic", "METAL", "PLASTIC"}

# Known section/model keywords used to detect reversed text in page footers
MODEL_KEYWORDS = [
    # VOLVO
    "VERSION", "FH", "FM", "FMX", "FE", "FL", "VM", "NL",
    # MERCEDES
    "ACTROS", "AXOR", "ANTOS", "AROCS", "ATEGO",
    # MAN
    "TG-X", "TG-S", "TG-M", "TG-L", "TG-A",
    "F2000", "F90", "M2000", "L2000",
    # SCANIA
    "SERIES", "STREAMLINE",
]

# Words to exclude from suitable_for (header/footer boilerplate)
EXCLUDE_WORDS = {
    "ORIGINAL", "PART", "NUMBERS", "MENTIONED", "ONLY", "FOR", "DESCRIPTION",
    "www.kahveci.com.tr", "kahveci@kahveci.com.tr", "SUITABLE", "OEM",
    "REFERANCE", "REFERENCE", "REF.", "KAHVECI", "VOLVO", "MERCEDES",
    "MAN", "SCANIA", "+90", "332", "239", "14", "00",
}


# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------
def setup_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS parts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            brand        TEXT NOT NULL,
            model        TEXT,
            kahveci_ref  TEXT NOT NULL,
            oem_ref      TEXT,
            suitable_for TEXT,
            material     TEXT,
            section      TEXT,
            page_number  INTEGER,
            image_path   TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_brand ON parts(brand)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_kahveci_ref ON parts(kahveci_ref)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_model ON parts(model)")
    conn.commit()
    return conn


# ---------------------------------------------------------------------------
# MAN garbled text cleaning
# ---------------------------------------------------------------------------
# Some MAN PDFs have doubled characters: MM550000..55663311 → M500.5631
_MAN_CLEAN = re.compile(r"(.)\1+")


def clean_man_ref(text: str) -> str | None:
    cleaned = _MAN_CLEAN.sub(r"\1", text)
    if KAHVECI_PATTERNS["MAN"].match(cleaned):
        return cleaned
    return None


# ---------------------------------------------------------------------------
# Index page parsing — build {section_number → model_name} mapping
# ---------------------------------------------------------------------------
def parse_index(brand: str, pdf_path: Path) -> dict[str, str]:
    """
    Parse the index page to build a mapping from section number (e.g. '01')
    to model name (e.g. 'FH VERSION 4').
    Returns {} if parsing fails.
    """
    mapping: dict[str, str] = {}
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            # Index is typically on pages 3-5 (0-indexed: 2-4)
            for page_idx in range(2, min(6, len(pdf.pages))):
                text = pdf.pages[page_idx].extract_text() or ""
                if "INDEX" not in text.upper():
                    continue
                # Find patterns like "01-07" or "08-12" followed by model names
                # Parse line by line
                lines = [l.strip() for l in text.splitlines() if l.strip()]
                for i, line in enumerate(lines):
                    # Range lines: "01-07 20 65-70 ..."
                    ranges = re.findall(r"(\d{2})-(\d{2})", line)
                    singles = re.findall(r"\b(\d{2})\b", line)
                    # Model names on same line start with "FOR "
                    models = re.findall(r"FOR\s+([A-Z0-9 \+\-\.&]+?)(?=FOR\s|\d{2}|$)", line)
                    if ranges or singles:
                        # Try to extract model from next line or same line
                        if not models and i + 1 < len(lines):
                            models = re.findall(
                                r"FOR\s+([A-Z0-9 \+\-\.&]+?)(?=FOR\s|\d{2}|$)",
                                lines[i + 1],
                            )
                        for j, (start, end) in enumerate(ranges):
                            model = models[j].strip() if j < len(models) else ""
                            if model:
                                for n in range(int(start), int(end) + 1):
                                    mapping[f"{n:02d}"] = model
                        for j, s in enumerate(singles):
                            model = models[j].strip() if j < len(models) else ""
                            if model:
                                mapping[s] = model
    except Exception as e:
        logging.warning(f"Index parsing failed for {brand}: {e}")
    return mapping


# ---------------------------------------------------------------------------
# Section detection from page words
# ---------------------------------------------------------------------------
def extract_section(words: list[dict], page_width: float, page_height: float,
                    index_map: dict[str, str]) -> str | None:
    """
    Detect the truck model/section from a page's word list.
    Strategy:
    1. Look for readable "FOR XXX" text at top or bottom of page
    2. Look for section number (e.g. "01") and map via index
    3. Look for reversed model keywords in footer area
    """
    bottom_threshold = page_height * 0.88
    top_threshold = page_height * 0.12

    # -- Strategy 1: readable "FOR XXX" text --
    for w in words:
        if w["text"].upper().startswith("FOR") and len(w["text"]) > 5:
            candidate = w["text"].replace("FOR", "").strip()
            if any(kw in candidate.upper() for kw in MODEL_KEYWORDS):
                return candidate

    # -- Strategy 2: section number at bottom corners --
    bottom_words = [w for w in words if w["top"] >= bottom_threshold]
    bottom_text = " ".join(w["text"] for w in bottom_words)
    nums = re.findall(r"\b(\d{2})\b", bottom_text)
    for n in nums:
        if n in index_map:
            return index_map[n]

    # -- Strategy 3: reversed model keywords in footer --
    if bottom_words:
        bottom_combined = "".join(w["text"] for w in bottom_words)
        reversed_text = bottom_combined[::-1].upper()
        for kw in MODEL_KEYWORDS:
            if kw in reversed_text:
                # Clean up the reversed string
                return reversed_text.strip()[:60]

    return None


# ---------------------------------------------------------------------------
# Image extraction helpers
# ---------------------------------------------------------------------------
def extract_page_images(fitz_page, brand: str, page_num: int) -> list[tuple]:
    """
    Extract part-sized images from a fitz page.
    Returns list of (fitz.Rect bbox, relative_path_str).
    Images smaller than 50×50 px are skipped (decorative elements).
    Uses get_image_info(xrefs=True) which reliably returns both bbox and xref.
    """
    result = []
    seen_xrefs: set[int] = set()

    try:
        img_info_list = fitz_page.get_image_info(xrefs=True)
    except Exception as e:
        logging.warning(f"[{brand}] get_image_info p{page_num}: {e}")
        return result

    for info in img_info_list:
        xref = info.get("xref", 0)
        if not xref or xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)

        img_w = info.get("width", 0)
        img_h = info.get("height", 0)
        if img_w < 50 or img_h < 50:
            continue

        raw_bbox = info.get("bbox")
        if not raw_bbox:
            continue
        bbox = fitz.Rect(raw_bbox)
        if bbox.is_empty:
            continue

        try:
            pix = fitz.Pixmap(fitz_page.parent, xref)

            # Convert CMYK (n>3) or any non-RGB colorspace to RGB
            if pix.colorspace and pix.colorspace.n != 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)

            if pix.width < 40 or pix.height < 40:
                pix = None
                continue

            img_filename = f"{brand}_p{page_num}_x{xref}.jpg"
            img_full_path = IMAGES_DIR / img_filename

            pix.save(str(img_full_path))
            pix = None

            rel_path = str(img_full_path.relative_to(BASE_DIR))
            result.append((bbox, rel_path))

        except Exception as e:
            logging.warning(f"[{brand}] Image save p{page_num} xref{xref}: {e}")

    return result


def find_nearest_image(kx: float, ky: float,
                       page_images: list[tuple],
                       assigned: set) -> str | None:
    """
    Given a KAHVECI REF center (kx, ky) in PDF points,
    return the relative path of the nearest unassigned image.
    Marks the image as assigned.
    """
    best_dist = float("inf")
    best_path = None

    for bbox, path in page_images:
        if path in assigned:
            continue
        # bbox center
        cx = (bbox.x0 + bbox.x1) / 2
        cy = (bbox.y0 + bbox.y1) / 2
        dist = math.hypot(cx - kx, cy - ky)
        if dist < best_dist:
            best_dist = dist
            best_path = path

    if best_path and best_dist < 300:  # max 300 pts away (~10 cm)
        assigned.add(best_path)
        return best_path
    return None


# ---------------------------------------------------------------------------
# Core part-detection logic (shared between text-based and OCR-based pages)
# ---------------------------------------------------------------------------
def extract_parts_from_words(
    words: list[dict],
    brand: str,
    page_num: int,
    section: str | None,
    pattern: re.Pattern,
    page_images: list[tuple],
) -> list[dict]:
    """
    Given a list of word dicts with keys: text, x0, x1, top, bottom.
    Returns list of part dicts ready for DB insertion.
    """
    parts = []
    assigned_images: set[str] = set()

    # --- Collect all KAHVECI REF candidates ---
    kahveci_hits: list[dict] = []
    for w in words:
        text = w["text"].strip()
        if pattern.match(text):
            kahveci_hits.append(w)
        elif brand == "MAN":
            cleaned = clean_man_ref(text)
            if cleaned:
                w = dict(w)
                w["text"] = cleaned
                kahveci_hits.append(w)

    if not kahveci_hits:
        return parts

    # --- For each KAHVECI REF, gather nearby OEM + suitable_for ---
    for kw in kahveci_hits:
        kx0, kx1 = kw["x0"], kw["x1"]
        ky_top, ky_bottom = kw["top"], kw["bottom"]
        kx_center = (kx0 + kx1) / 2
        ky_center = (ky_top + ky_bottom) / 2
        kw_text = kw["text"]

        x_margin = 18  # horizontal tolerance in pts

        # Words below (same column)
        nearby_below = [
            w for w in words
            if w["x0"] >= kx0 - x_margin
            and w["x1"] <= kx1 + x_margin
            and w["top"] >= ky_top + 2
            and w["top"] <= ky_top + 72
            and w["text"] != kw_text
        ]

        # Words on same row to the right (for +STREAM etc.)
        nearby_right = [
            w for w in words
            if w["top"] >= ky_top - 6
            and w["bottom"] <= ky_bottom + 6
            and w["x0"] > kx1
            and w["x0"] <= kx1 + 90
            and w["text"] != kw_text
        ]

        nearby = nearby_below + nearby_right

        oem_refs: list[str] = []
        suitable_parts: list[str] = []
        material: str | None = None

        for w in nearby:
            text = w["text"].strip()
            if not text or text in EXCLUDE_WORDS:
                continue
            # Skip other KAHVECI REFs
            if pattern.match(text):
                continue
            if brand == "MAN" and clean_man_ref(text):
                continue
            # OEM REF?
            if OEM_PATTERN.match(text):
                oem_refs.append(text)
            elif text in MATERIAL_WORDS:
                material = text.capitalize()
            elif text.upper() not in EXCLUDE_WORDS:
                suitable_parts.append(text)

        # Only keep parts that have at least an OEM ref or meaningful suitable_for
        if not oem_refs and not suitable_parts:
            continue

        # Image matching
        img_path = find_nearest_image(
            kx_center, ky_center, page_images, assigned_images
        )

        parts.append({
            "brand": brand,
            "model": section,
            "kahveci_ref": kw_text,
            "oem_ref": ", ".join(oem_refs) if oem_refs else None,
            "suitable_for": " ".join(suitable_parts) if suitable_parts else None,
            "material": material,
            "section": section,
            "page_number": page_num,
            "image_path": img_path,
        })

    return parts


# ---------------------------------------------------------------------------
# Text-based PDF extraction (VOLVO, MERCEDES, MAN)
# ---------------------------------------------------------------------------
def extract_text_pdf(brand: str, pdf_path: Path, conn: sqlite3.Connection,
                     index_map: dict[str, str]) -> int:
    total = 0
    pattern = KAHVECI_PATTERNS[brand]
    fitz_doc = fitz.open(str(pdf_path))

    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                words = page.extract_words()
                if not words:
                    continue

                section = extract_section(
                    words, page.width, page.height, index_map
                )

                fitz_page = fitz_doc[page_num - 1]
                page_images = extract_page_images(fitz_page, brand, page_num)

                parts = extract_parts_from_words(
                    words, brand, page_num, section, pattern, page_images
                )

                for part in parts:
                    conn.execute(
                        """
                        INSERT INTO parts
                            (brand, model, kahveci_ref, oem_ref, suitable_for,
                             material, section, page_number, image_path)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            part["brand"], part["model"], part["kahveci_ref"],
                            part["oem_ref"], part["suitable_for"],
                            part["material"], part["section"],
                            part["page_number"], part["image_path"],
                        ),
                    )
                    total += 1

                conn.commit()

                if page_num % 20 == 0:
                    print(f"  [{brand}] page {page_num}/{len(pdf.pages)} — {total} parts so far")
    finally:
        fitz_doc.close()

    return total


# ---------------------------------------------------------------------------
# Tesseract OCR helper (no pytesseract dependency)
# ---------------------------------------------------------------------------
def run_tesseract(image_path: str | Path, scale: float = 1.0) -> list[dict]:
    """
    Run tesseract on an image file and return word dicts with positions.
    Coordinates are divided by `scale` to map back to PDF points.
    Uses bytes output to avoid encoding issues with tesseract stderr.
    """
    result = subprocess.run(
        ["tesseract", str(image_path), "stdout", "--psm", "6", "tsv"],
        capture_output=True,
        timeout=60,
    )
    stdout = result.stdout.decode("utf-8", errors="replace")
    words: list[dict] = []
    lines = stdout.strip().splitlines()
    if len(lines) < 2:
        return words

    for line in lines[1:]:
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        try:
            conf = float(cols[10])
            text = cols[11].strip()
            if conf < 30 or not text:
                continue
            left = int(cols[6]) / scale
            top = int(cols[7]) / scale
            width = int(cols[8]) / scale
            height = int(cols[9]) / scale
            words.append({
                "text": text,
                "x0": left,
                "x1": left + width,
                "top": top,
                "bottom": top + height,
            })
        except (ValueError, IndexError):
            continue
    return words


# ---------------------------------------------------------------------------
# SCANIA OCR extraction
# ---------------------------------------------------------------------------
def extract_scania(conn: sqlite3.Connection, index_map: dict[str, str]) -> int:
    import shutil

    brand = "SCANIA"
    pdf_path = PDFS[brand]
    total = 0
    scania_pattern = KAHVECI_PATTERNS["SCANIA"]

    fitz_doc = fitz.open(str(pdf_path))
    scale = 2.0

    # Use DATA_DIR as temp — avoids macOS sandbox restrictions on /tmp for tesseract
    scania_tmp = DATA_DIR / "_scania_ocr_tmp"
    scania_tmp.mkdir(exist_ok=True)

    try:
        for page_idx in range(len(fitz_doc)):
            page_num = page_idx + 1
            fitz_page = fitz_doc[page_idx]

            # Render page at 2× scale for better OCR
            pix = fitz_page.get_pixmap(matrix=fitz.Matrix(scale, scale))
            if pix.colorspace and pix.colorspace.n != 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)

            img_path = scania_tmp / f"scania_p{page_num}.png"
            pix.save(str(img_path))
            pix = None

            words = run_tesseract(img_path, scale=scale)
            if not words:
                logging.warning(f"[SCANIA] No OCR text on page {page_num}")
                continue

            # Auto-detect SCANIA ref pattern from early pages
            if page_num <= 10:
                for w in words:
                    m = re.match(r"^([A-Z]{2,4})\d+\.\d+$", w["text"])
                    if m and m.group(1) not in {"FOR", "OEM", "REF", "RH", "LH"}:
                        scania_pattern = re.compile(
                            rf"^{re.escape(m.group(1))}\d+\.\d+$"
                        )
                        break

            section = extract_section(
                words, fitz_page.rect.width, fitz_page.rect.height, index_map
            )
            page_images = extract_page_images(fitz_page, brand, page_num)
            parts = extract_parts_from_words(
                words, brand, page_num, section, scania_pattern, page_images
            )

            for part in parts:
                conn.execute(
                    """
                    INSERT INTO parts
                        (brand, model, kahveci_ref, oem_ref, suitable_for,
                         material, section, page_number, image_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        part["brand"], part["model"], part["kahveci_ref"],
                        part["oem_ref"], part["suitable_for"],
                        part["material"], part["section"],
                        part["page_number"], part["image_path"],
                    ),
                )
                total += 1

            conn.commit()

            if page_num % 10 == 0:
                print(f"  [SCANIA] page {page_num}/{len(fitz_doc)} — {total} parts so far")

    finally:
        if scania_tmp.exists():
            shutil.rmtree(scania_tmp)

    fitz_doc.close()
    return total


# ---------------------------------------------------------------------------
# JSON export
# ---------------------------------------------------------------------------
def export_json(conn: sqlite3.Connection) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    rows = conn.execute(
        """
        SELECT id, brand, model, kahveci_ref, oem_ref, suitable_for,
               material, section, page_number, image_path
        FROM parts
        ORDER BY brand, id
        """
    ).fetchall()

    cols = [
        "id", "brand", "model", "kahveci_ref", "oem_ref",
        "suitable_for", "material", "section", "page_number", "image_path",
    ]
    parts = [dict(zip(cols, row)) for row in rows]

    out_path = DATA_DIR / "parts.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(parts, f, indent=2, ensure_ascii=False)

    print(f"Exported {len(parts)} parts → {out_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    IMAGES_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)

    conn = setup_db()
    conn.execute("DELETE FROM parts")
    conn.commit()

    print("=" * 55)
    print("  Meta Trucks Parts Extraction Pipeline")
    print("=" * 55)

    for brand in ["VOLVO", "MERCEDES", "MAN"]:
        print(f"\n[{brand}] Starting...")
        index_map = parse_index(brand, PDFS[brand])
        print(f"  Index map: {len(index_map)} sections parsed")
        n = extract_text_pdf(brand, PDFS[brand], conn, index_map)
        print(f"  [{brand}] Done — {n} parts extracted")

    print("\n[SCANIA] Starting (OCR mode)...")
    index_map = parse_index("SCANIA", PDFS["SCANIA"])
    n = extract_scania(conn, index_map)
    print(f"  [SCANIA] Done — {n} parts extracted")

    print("\n" + "=" * 55)
    print("  Extraction Summary")
    print("=" * 55)
    for row in conn.execute("SELECT brand, COUNT(*) FROM parts GROUP BY brand ORDER BY brand"):
        print(f"  {row[0]:12s}: {row[1]:5d} parts")
    total = conn.execute("SELECT COUNT(*) FROM parts").fetchone()[0]
    print(f"  {'TOTAL':12s}: {total:5d} parts")

    images_saved = len(list(IMAGES_DIR.glob("*.jpg")))
    print(f"  {'Images':12s}: {images_saved:5d} saved")

    export_json(conn)
    conn.close()

    print(f"\nDone! Database: {DB_PATH}")
    print(f"       Warnings: {LOG_PATH}")


if __name__ == "__main__":
    main()
