"""Offline ingestion of operator-reviewed public notices only."""
import argparse
import json
from pathlib import Path

from .resident_retrieval import clean, create_elastic, redact_document, searchable


def reading_order(rows):
    lines = []
    for box, (word, _) in sorted(rows, key=lambda row: min(y for _, y in row[0])):
        top = min(y for _, y in box)
        bottom = max(y for _, y in box)
        center = (top + bottom) / 2
        if not lines or abs(center - lines[-1][0]) > (bottom - top) * 0.55:
            lines.append((center, []))
        lines[-1][1].append((min(x for x, _ in box), max(x for x, _ in box), bottom - top, word))
    rendered = []
    for _, words in lines:
        parts = []
        previous_right = None
        for left, right, height, word in sorted(words):
            if previous_right is not None:
                parts.append("\t" if left - previous_right > 2 * height else " ")
            parts.append(word)
            previous_right = right
        rendered.append("".join(parts))
    return "\n".join(rendered)


def pages(path, ocr=None):
    import fitz
    import numpy as np
    from PIL import Image
    from io import BytesIO

    def recognize(image):
        nonlocal ocr
        if ocr is None:
            from paddleocr import PaddleOCR
            ocr = PaddleOCR(lang="korean", use_gpu=False, show_log=False)
        rows = ocr.ocr(np.asarray(image.convert("RGB")), cls=False)[0] or []
        if not rows or any(score < 0.85 for _, (_, score) in rows):
            raise ValueError("OCR confidence requires manual review")
        return reading_order(rows)

    if path.suffix.lower() == ".pdf":
        with fitz.open(path) as pdf:
            for page in pdf:
                text = page.get_text().strip()
                if not text:
                    pix = page.get_pixmap(dpi=200)
                    with Image.open(BytesIO(pix.tobytes("png"))) as img:
                        text = recognize(img)
                yield page.number + 1, text
    else:
        with Image.open(path) as image:
            yield 1, recognize(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--index", action="store_true")
    group.add_argument("--file", type=Path)
    for key in ("id", "region", "title", "url", "checked-at"):
        parser.add_argument("--" + key)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.index:
        from .resident_center_agent import _documents
        create_elastic(tuple(searchable(doc) for doc in _documents()))
        return
    if not all([args.id, args.region, args.title, args.url, args.checked_at, args.output]):
        parser.error("Provide id, region, title, url, checked-at and output")
    docs = []
    for page, text in pages(args.file):
        text = redact_document(text)
        if text == "[비공개]":
            raise ValueError("Document requires manual privacy review")
        for start in range(0, len(text), 1200):
            docs.append(clean(dict(id=f"{args.id}-p{page}-{start}", page=page, region=args.region,
                                   title=args.title, keywords=[args.title], source_title=args.title,
                                   source_url=args.url, checked_at=args.checked_at, effective_date=None,
                                   content=text[start:start + 1200], limitations="공개자료 원문 확인 필요")))
    with args.output.open("x", encoding="utf8") as output:
        json.dump(docs, output, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
