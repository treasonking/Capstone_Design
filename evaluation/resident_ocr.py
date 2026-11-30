"""Paired field check on synthetic OCR transcriptions; run on either checkout."""
import argparse
import json
import re
from pathlib import Path

from backend.app.detection.pii_detector import detect_pii
from backend.app.engine.masking import apply_masking

DOCUMENTS = [
    ("dev-phone", "dev", "연락처: 0 1 0 1 2 3 4 5 6 7 8", "01012345678", True),
    ("dev-registry", "dev", "문서번호: 0 1 0 1 2 3 4 5 6 7 8", "01012345678", False),
    ("eval-A", "eval", "휴대전화: 01 0-56 78-90 12", "01056789012", True),
    ("eval-B", "eval", "주민번호: 90 0101-1 234 567", "9001011234567", True),
    ("eval-C", "eval", "접수번호: 01 0-56 78-90 12", "01056789012", False),
    ("eval-D", "eval", "문서번호: 90 0101-1 234 567", "9001011234567", False),
]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--transcripts", type=Path)
    args = parser.parse_args()
    rows = []
    actual = json.loads(args.transcripts.read_text(encoding="utf8")) if args.transcripts else None
    for doc, split, value, digits, pii in DOCUMENTS:
        if actual is not None:
            value = actual[doc]
            if value is None:
                rows.append(dict(id=doc, split=split, pii=pii, excluded=True))
                continue
        text = apply_masking(value, detect_pii(value))
        rows.append(dict(id=doc, split=split, pii=pii, recoverable=digits in re.sub(r"\D", "", text),
                         changed=text != value, readable=digits in re.sub(r"\D", "", value)))
    args.output.write_text(json.dumps(rows, indent=2), encoding="utf8")
