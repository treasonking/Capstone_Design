"""Run real local OCR on a generated Korean public notice image and scanned PDF."""
import argparse
import json
import tempfile
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont
from backend.app.services.resident_ingest import pages
from evaluation.resident_ocr import DOCUMENTS

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        image = Image.new("RGB", (720, 120), "white")
        ImageDraw.Draw(image).text((24, 24), "주민센터 방문 안내", fill="black",
                                   font=ImageFont.truetype(args.font, 44))
        png = folder / "notice.png"
        image.save(png)
        pdf = folder / "scan.pdf"
        with fitz.open() as doc:
            page = doc.new_page(width=540, height=90)
            page.insert_image(page.rect, filename=str(png))
            doc.save(pdf)
        results = {}
        for path in [png, pdf]:
            results[path.suffix] = list(pages(path))
        from paddleocr import PaddleOCR
        engine = PaddleOCR(lang="korean", use_gpu=False, show_log=False)
        for doc, _, field, _, _ in DOCUMENTS:
            sample = Image.new("RGB", (1050, 112), "white")
            ImageDraw.Draw(sample).text((20, 20), field, fill="black",
                                        font=ImageFont.truetype(args.font, 44))
            path = folder / (doc + ".png")
            sample.save(path)
            try:
                results[doc] = list(pages(path, engine))[0][1]
            except ValueError:
                results[doc] = None  # Excluded by confidence gate before indexing.
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
