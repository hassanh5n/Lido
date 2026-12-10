import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import HTTPException


def assert_public_url(raw_url: str) -> str:
    """Validate that a URL uses http/https and resolves only to global public IPs."""
    url = raw_url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Invalid URL")

    if "://" not in url and not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"

    parsed = urlparse(url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise HTTPException(status_code=400, detail="Invalid URL")

    try:
        addr_info = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise HTTPException(status_code=400, detail="Could not resolve hostname") from exc

    if not addr_info:
        raise HTTPException(status_code=400, detail="Could not resolve hostname")

    for res in addr_info:
        ip_str = res[4][0].split("%")[0]
        ip = ipaddress.ip_address(ip_str)
        if not ip.is_global:
            raise HTTPException(
                status_code=400,
                detail="Private or local addresses are not allowed",
            )

    return parsed.geturl()
