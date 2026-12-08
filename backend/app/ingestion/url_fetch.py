from __future__ import annotations

import ipaddress
import socket
from urllib.parse import SplitResult, urlparse, urlunsplit

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.ingestion.extractors import extract_url_text

logger = get_logger(__name__)

_ALLOWED_SCHEMES = {"http", "https"}
_ALLOWED_PORTS = {80, 443}
_ALLOWED_CONTENT_TYPES = {
    "text/html",
    "application/xhtml+xml",
    "text/plain",
    "text/markdown",
}
_MAX_REDIRECTS = 4


class UrlImportError(ValueError):
    pass


def _default_port(scheme: str) -> int:
    return 443 if scheme == "https" else 80


def _parse_public_url(url: str) -> SplitResult:
    parsed = urlparse(url)
    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise UrlImportError("Only http and https URLs are supported")
    if parsed.username or parsed.password:
        raise UrlImportError("URLs with embedded credentials are not allowed")
    if not parsed.hostname:
        raise UrlImportError("URL has no hostname")
    try:
        port = parsed.port
    except ValueError as exc:
        raise UrlImportError("URL has an invalid port") from exc
    if port is not None and port not in _ALLOWED_PORTS:
        raise UrlImportError("Only ports 80 and 443 are allowed")
    return parsed


def _resolve_public_addresses(host: str, port: int) -> list[str]:
    """Resolve a host once and return only globally routable addresses.

    ``fetch_url`` connects to one of the returned addresses directly instead of
    handing the hostname to the HTTP client. The address that is checked here is
    therefore the address that is dialled: a second DNS answer cannot redirect
    the request into a private network (DNS rebinding).
    """
    try:
        infos = socket.getaddrinfo(
            host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
        )
    except socket.gaierror as exc:
        raise UrlImportError(f"Could not resolve host: {host}") from exc

    addresses: list[str] = []
    for info in infos:
        raw = info[4][0]
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError as exc:
            raise UrlImportError(f"Host resolved to an invalid address: {raw}") from exc
        if not ip.is_global:
            raise UrlImportError("Private, loopback and reserved addresses are blocked")
        value = str(ip)
        if value not in addresses:
            addresses.append(value)
    if not addresses:
        raise UrlImportError(f"Could not resolve host: {host}")
    return addresses


def validate_public_url(url: str) -> None:
    """Reject URLs that could reach a non-public network."""
    parsed = _parse_public_url(url)
    _resolve_public_addresses(
        parsed.hostname or "", parsed.port or _default_port(parsed.scheme)
    )


def _ascii_host(parsed: SplitResult) -> str:
    host = parsed.hostname or ""
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise UrlImportError("Hostname is not valid IDNA") from exc


def _host_header(parsed: SplitResult) -> str:
    host = _ascii_host(parsed)
    if ":" in host:
        host = f"[{host}]"
    default = _default_port(parsed.scheme)
    port = parsed.port or default
    return host if port == default else f"{host}:{port}"


def _pinned_url(parsed: SplitResult, address: str) -> str:
    host = f"[{address}]" if ":" in address else address
    port = parsed.port or _default_port(parsed.scheme)
    return urlunsplit((parsed.scheme, f"{host}:{port}", parsed.path or "/", parsed.query, ""))


def _request_once(
    client: httpx.Client, parsed: SplitResult, target: str
) -> tuple[int, dict[str, str], bytes]:
    headers = {"Host": _host_header(parsed)}
    extensions = (
        {"sni_hostname": _ascii_host(parsed).encode("ascii")}
        if parsed.scheme == "https"
        else None
    )
    with client.stream("GET", target, headers=headers, extensions=extensions) as response:
        status = response.status_code
        response_headers = {k.lower(): v for k, v in response.headers.items()}
        if status in {301, 302, 303, 307, 308} or status >= 400:
            return status, response_headers, b""
        content_type = response_headers.get("content-type", "").split(";")[0].strip().lower()
        if content_type not in _ALLOWED_CONTENT_TYPES:
            raise UrlImportError(f"Unsupported content type: {content_type or 'unknown'}")
        chunks: list[bytes] = []
        total = 0
        for chunk in response.iter_bytes():
            total += len(chunk)
            if total > settings.max_url_bytes:
                raise UrlImportError("Web page is too large to import")
            chunks.append(chunk)
        return status, response_headers, b"".join(chunks)


def fetch_url(url: str) -> tuple[str, str, str]:
    """Return (final_url, title, text). SSRF-validated, DNS-pinned, size-limited.

    Each hop is resolved once, checked to be globally routable, and then fetched
    from that exact address with the original ``Host`` header and TLS SNI. The
    HTTP client never performs its own DNS lookup for the hostname, which closes
    the validate-then-connect time-of-check/time-of-use gap.
    """
    current = url
    for _ in range(_MAX_REDIRECTS + 1):
        parsed = _parse_public_url(current)
        port = parsed.port or _default_port(parsed.scheme)
        addresses = _resolve_public_addresses(parsed.hostname or "", port)
        result = None
        connect_error: httpx.ConnectError | None = None
        for address in addresses:
            target = _pinned_url(parsed, address)
            # A fresh client per attempt keeps a TLS connection from being reused
            # for a different hostname that happens to share the same address.
            with httpx.Client(
                timeout=httpx.Timeout(20.0),
                follow_redirects=False,
                headers={
                    "User-Agent": "PKGE/1.0 (+personal knowledge importer; respectful fetcher)",
                    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
                },
            ) as client:
                try:
                    result = _request_once(client, parsed, target)
                    break
                except httpx.ConnectError as exc:
                    # Try the next validated address (common on dual-stack hosts
                    # where IPv6 is listed first but not routable).
                    connect_error = exc
                    continue
                except httpx.HTTPError as exc:
                    raise UrlImportError(f"Could not fetch URL: {exc}") from exc
        if result is None:
            raise UrlImportError(f"Could not fetch URL: {connect_error}") from connect_error
        status, response_headers, body = result

        if status in {301, 302, 303, 307, 308}:
            location = response_headers.get("location")
            if not location:
                raise UrlImportError("Redirect without a location")
            current = str(httpx.URL(current).join(location))
            continue
        if status >= 400:
            raise UrlImportError(f"Source returned HTTP {status}")

        content_type = response_headers.get("content-type", "").split(";")[0].strip().lower()
        # ``response.encoding`` is not available after the stream closes; parse
        # the charset from the header instead.
        charset = None
        raw_content_type = response_headers.get("content-type", "")
        for part in raw_content_type.split(";")[1:]:
            key, _, value = part.strip().partition("=")
            if key.lower() == "charset" and value:
                charset = value.strip("\"' ")
                break
        try:
            text_body = body.decode(charset or "utf-8", errors="replace")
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

    raise UrlImportError("Too many redirects")
