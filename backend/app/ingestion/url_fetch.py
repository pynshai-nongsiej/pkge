from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.ingestion.extractors import extract_url_text

logger = get_logger(__name__)


class UrlImportError(ValueError):
    pass


def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise UrlImportError("Only http and https URLs are supported")
    if parsed.username or parsed.password:
        raise UrlImportError("URLs with embedded credentials are not allowed")
    if not parsed.hostname:
        raise UrlImportError("URL has no hostname")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in {80, 443}:
        raise UrlImportError("Only ports 80 and 443 are allowed")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UrlImportError(f"Could not resolve host: {parsed.hostname}") from exc
    for info in addresses:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise UrlImportError("Private, loopback and reserved addresses are blocked")


def fetch_url(url: str) -> tuple[str, str, str]:
    """Return (final_url, title, text). SSRF-validated, size-limited."""
    current = url
    headers = {
        "User-Agent": "PKGE/1.0 (+personal knowledge importer; respectful fetcher)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
    }
    with httpx.Client(timeout=httpx.Timeout(20.0), follow_redirects=False, headers=headers) as client:
        for _ in range(4):
            validate_public_url(current)
            try:
                with client.stream("GET", current) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise UrlImportError("Redirect without a location")
                        current = str(httpx.URL(current).join(location))
                        continue
                    if response.status_code >= 400:
                        raise UrlImportError(f"Source returned HTTP {response.status_code}")
                    content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
                    if content_type not in {
                        "text/html", "application/xhtml+xml", "text/plain", "text/markdown",
                    }:
                        raise UrlImportError(f"Unsupported content type: {content_type or 'unknown'}")
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in response.iter_bytes():
                        total += len(chunk)
                        if total > settings.max_url_bytes:
                            raise UrlImportError("Web page is too large to import")
                        chunks.append(chunk)
                    body = b"".join(chunks)
                    break
            except httpx.HTTPError as exc:
                raise UrlImportError(f"Could not fetch URL: {exc}") from exc
        else:
            raise UrlImportError("Too many redirects")

        encoding = response.encoding or "utf-8"
        try:
            text_body = body.decode(encoding, errors="replace")
        except LookupError:
            text_body = body.decode("utf-8", errors="replace")

    if content_type in {"text/plain", "text/markdown"}:
        title = urlparse(current).path.rsplit("/", 1)[-1] or current
        text = text_body
    else:
        title, text = extract_url_text(text_body)
    if not text.strip():
        raise UrlImportError("No readable text found at this URL")
    return current, title.strip() or current, text
