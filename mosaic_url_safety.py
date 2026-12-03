"""URL policy for Mosaic's browser gate.

The visual gate is a local design check, not a general-purpose web fetcher. It
only renders a page the caller built on this machine, or a dev server on the
loopback interface. Keeping this rule in one tiny module means the target check
and the subresource guard cannot drift apart.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
SAFE_SCHEMES = {"data", "blob", "about", "file"}


def _host(url: str) -> str | None:
    try:
        return (urlsplit(url).hostname or "").lower() or None
    except ValueError:
        return None


def is_loopback_url(url: str) -> bool:
    """Return whether a target is a local file or an http(s) loopback page."""
    if not isinstance(url, str) or not url:
        return False
    if url.startswith("file:"):
        return True
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    return parsed.scheme.lower() in {"http", "https"} and _host(url) in LOOPBACK_HOSTS


def is_allowed_visual_url(url: str) -> bool:
    """Return whether a browser request may proceed.

    Local files, inline data and loopback dev-server requests are allowed.
    Every remote host, including redirects, metadata endpoints and LAN
    addresses, is rejected before the request leaves the browser.
    """
    if not isinstance(url, str) or not url:
        return False
    try:
        scheme = urlsplit(url).scheme.lower()
    except ValueError:
        return False
    if scheme in SAFE_SCHEMES:
        return True
    if scheme not in {"http", "https"}:
        return False
    return _host(url) in LOOPBACK_HOSTS


def local_page_root(url: str) -> Path | None:
    """Return the folder that owns a local file target, if any."""
    if not isinstance(url, str) or not url.startswith("file:"):
        return None
    try:
        path = Path(url2pathname(unquote(urlsplit(url).path))).resolve()
    except (OSError, ValueError):
        return None
    return path.parent


def is_allowed_visual_subresource(url: str, page_root: Path | None = None) -> bool:
    """Allow local page subresources only from the page's own folder."""
    if not is_allowed_visual_url(url):
        return False
    if page_root is None or not url.startswith("file:"):
        return True
    try:
        path = Path(url2pathname(unquote(urlsplit(url).path))).resolve()
        path.relative_to(page_root)
    except (OSError, ValueError):
        return False
    return True
