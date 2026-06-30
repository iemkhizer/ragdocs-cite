"""Docs-site loader (sitemap-driven crawl + HTML cleaning).

Given a sitemap URL (or a single page URL, or a site root), this loader collects
page URLs, fetches each page, strips navigation/boilerplate with BeautifulSoup,
and splits the readable content into heading-delimited `Document` sections that
keep the page URL and section title for citation.

An optional Playwright path renders JavaScript-heavy sites; it is only used when
`render_js=True` and the `playwright` package is installed.
"""

from __future__ import annotations

import logging
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from app.config import get_settings
from app.models.schemas import Document, SourceType

logger = logging.getLogger("ragdocs.web")

_BOILERPLATE_TAGS = ["nav", "header", "footer", "aside", "script", "style", "noscript", "form"]
_HEADING_TAGS = ["h1", "h2", "h3", "h4"]


def _http_get(url: str) -> str | None:
    settings = get_settings()
    try:
        resp = requests.get(
            url,
            timeout=settings.request_timeout_seconds,
            headers={"User-Agent": "ragdocs-cite/0.1 (+ingestion)"},
        )
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return None


def _render_js(url: str) -> str | None:
    """Render a page with Playwright if available; otherwise fall back to None."""

    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        logger.warning("render_js requested but Playwright is not installed; skipping %s", url)
        return None

    settings = get_settings()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(url, timeout=settings.request_timeout_seconds * 1000)
            page.wait_for_load_state("networkidle")
            html = page.content()
            browser.close()
            return html
    except Exception as exc:  # pragma: no cover - environment dependent
        logger.warning("Playwright render failed for %s: %s", url, exc)
        return None


def discover_urls(path: str, max_pages: int | None = None) -> list[str]:
    """Resolve `path` into a list of page URLs to fetch.

    Handles: a sitemap URL, a sitemap index (nested sitemaps), a site root
    (tries `/sitemap.xml`), or a single page URL.
    """

    settings = get_settings()
    cap = max_pages or settings.web_crawl_max_pages
    candidate = path

    looks_like_sitemap = candidate.endswith(".xml") or "sitemap" in candidate.lower()

    # If a bare site root is given, probe for a sitemap first.
    if not looks_like_sitemap and urlparse(candidate).path in ("", "/"):
        probe = urljoin(candidate, "/sitemap.xml")
        if _http_get(probe) is not None:
            candidate = probe
            looks_like_sitemap = True

    if not looks_like_sitemap:
        return [candidate]

    urls = _parse_sitemap(candidate, cap, seen=set())
    return urls[:cap]


def _parse_sitemap(url: str, cap: int, seen: set[str]) -> list[str]:
    """Recursively parse a sitemap or sitemap index into page URLs."""

    if url in seen or len(seen) > 50:
        return []
    seen.add(url)

    xml = _http_get(url)
    if not xml:
        return []

    soup = BeautifulSoup(xml, "xml")
    urls: list[str] = []

    # Sitemap index -> recurse into child sitemaps.
    sitemap_nodes = soup.find_all("sitemap")
    if sitemap_nodes:
        for node in sitemap_nodes:
            loc = node.find("loc")
            if loc and loc.text:
                urls.extend(_parse_sitemap(loc.text.strip(), cap, seen))
                if len(urls) >= cap:
                    break
        return urls

    # Regular urlset.
    for node in soup.find_all("url"):
        loc = node.find("loc")
        if loc and loc.text:
            urls.append(loc.text.strip())
            if len(urls) >= cap:
                break
    return urls


def _clean_soup(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(_BOILERPLATE_TAGS):
        tag.decompose()
    return soup


def _page_title(soup: BeautifulSoup) -> str:
    if soup.title and soup.title.text.strip():
        return soup.title.text.strip()
    h1 = soup.find("h1")
    return h1.get_text(strip=True) if h1 else ""


def _extract_sections(soup: BeautifulSoup, page_title: str) -> list[tuple[str, str]]:
    """Split a cleaned page into (section_title, text) pairs along headings.

    Walks the main content in document order, starting a new section at each
    heading and accumulating paragraph/list text under it.
    """

    root = soup.find("main") or soup.find("article") or soup.body or soup
    sections: list[tuple[str, list[str]]] = []
    current_title = page_title
    current: list[str] = []

    for element in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "pre", "td"]):
        name = element.name
        text = element.get_text(" ", strip=True)
        if not text:
            continue
        if name in _HEADING_TAGS:
            if current:
                sections.append((current_title, current))
            current_title = text
            current = []
        else:
            current.append(text)

    if current:
        sections.append((current_title, current))

    return [(title, "\n".join(parts)) for title, parts in sections if "".join(parts).strip()]


def load_url(url: str, source_name: str, render_js: bool = False) -> list[Document]:
    """Fetch and parse a single page URL into `Document` sections."""

    html = _render_js(url) if render_js else _http_get(url)
    if html is None and render_js:
        html = _http_get(url)  # fall back to static fetch
    if not html:
        return []

    soup = _clean_soup(html)
    page_title = _page_title(soup)
    documents: list[Document] = []

    for section_title, text in _extract_sections(soup, page_title):
        documents.append(
            Document(
                source_type=SourceType.web,
                source_name=source_name,
                section_title=section_title or page_title,
                url_or_page=url,
                text=text,
                extra={"page_title": page_title},
            )
        )
    return documents


def load_web(path: str, source_name: str | None = None, render_js: bool = False) -> list[Document]:
    """Crawl a sitemap/site/page and return parsed `Document` sections.

    Args:
        path: Sitemap URL, site root, or single page URL.
        source_name: Optional display name; defaults to the site host.
        render_js: If true, render pages with Playwright (if installed).
    """

    name = source_name or urlparse(path).netloc or path
    urls = discover_urls(path)
    logger.info("Web loader discovered %d page(s) from %s", len(urls), path)

    documents: list[Document] = []
    for url in urls:
        documents.extend(load_url(url, source_name=name, render_js=render_js))
    return documents
