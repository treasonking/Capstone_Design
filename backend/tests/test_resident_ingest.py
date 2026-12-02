import pytest

from backend.app.services.resident_ingest import pages, reading_order


def test_wide_ocr_gap_is_a_column_boundary():
    def word(x, text):
        return ([[x, 0], [x+25, 0], [x+25, 12], [x, 12]], (text, 0.99))
    assert reading_order([word(70, "5678"), word(0, "010")]) == "010\t5678"


def test_pdf_page_order_and_scan_routing(tmp_path):
    fitz = pytest.importorskip("fitz")
    pytest.importorskip("PIL")
    pytest.importorskip("numpy")
    pdf = tmp_path / "notice.pdf"
    with fitz.open() as doc:
        doc.new_page().insert_text((72, 72), "Public notice")
        doc.new_page()
        doc.save(pdf)

    class FakeOCR:
        def ocr(self, image, cls):
            return [[[[[0, 0], [80, 0], [80, 20], [0, 20]], ("스캔 안내", 0.99)]]]

    assert list(pages(pdf, FakeOCR())) == [(1, "Public notice"), (2, "스캔 안내")]
