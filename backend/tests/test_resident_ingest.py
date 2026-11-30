import pytest

from backend.app.services.resident_ingest import pages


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
