"""Unit tests for the source loaders (offline)."""

import os

import fitz

from app.ingestion.loaders.openapi_loader import load_openapi
from app.ingestion.loaders.pdf_loader import load_pdf
from app.ingestion.loaders import web_loader
from app.models.schemas import SourceType

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_data")


def test_pdf_loader_extracts_pages_and_headings(tmp_path):
    path = str(tmp_path / "doc.pdf")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((60, 60), "Security", fontsize=22)
    page.insert_text((60, 100), "Rotate your API key from the dashboard.", fontsize=11)
    doc.save(path)
    doc.close()

    docs = load_pdf(path)
    assert docs
    assert all(d.source_type == SourceType.pdf for d in docs)
    assert any(d.url_or_page.startswith("p.") for d in docs)
    assert any("rotate" in d.text.lower() for d in docs)


def test_openapi_loader_one_document_per_operation():
    docs = load_openapi(os.path.join(SAMPLE_DIR, "openapi.yaml"))
    locators = {d.url_or_page for d in docs}
    assert "POST /api-keys/{keyId}/rotate" in locators
    assert "POST /auth/login" in locators
    assert all(d.source_type == SourceType.openapi for d in docs)
    rotate = next(d for d in docs if d.url_or_page == "POST /api-keys/{keyId}/rotate")
    assert "rotate" in rotate.text.lower()
    assert "keyId" in rotate.text


def test_web_loader_strips_boilerplate_and_splits_sections():
    with open(os.path.join(SAMPLE_DIR, "docs", "api-keys.html"), encoding="utf-8") as fh:
        html = fh.read()
    soup = web_loader._clean_soup(html)
    text = soup.get_text()
    assert "Home | Guides" not in text  # nav removed
    assert "All rights reserved" not in text  # footer removed
    sections = web_loader._extract_sections(soup, web_loader._page_title(soup))
    titles = {t for t, _ in sections}
    assert any("Rotating" in t for t in titles)
