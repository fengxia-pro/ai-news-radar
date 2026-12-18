"""Defensive outbound policy for public news requests, including redirections."""
import ipaddress
import socket
import os
import re
from functools import lru_cache
from urllib.parse import urlsplit

from requests.adapters import HTTPAdapter
from requests.exceptions import InvalidURL


SYNTHETIC = ipaddress.ip_network("198.18.0.0/15")


@lru_cache(maxsize=1)
def synthetic_desktop_dns():
    # Some Windows desktop DNS services use transient test-range answers for
    # every remote site. Never accept that range in the production workflow.
    if os.name != "nt" or "GITHUB_ACTIONS" in os.environ:
        return False
    for domain in ("www.nsfc.gov.cn", "api.github.com"):
        try:
            records = socket.getaddrinfo(domain, 443, type=socket.SOCK_STREAM)
            if not records or not all(ipaddress.ip_address(r[4][0]) in SYNTHETIC for r in records):
                return False
        except (OSError, ValueError):
            return False
    return True


def public_host(url, resolver=socket.getaddrinfo, *, desktop=False):
    """Fail closed if a public provider points to a local service. Never log the URL."""
    try:
        dest = urlsplit(url)
        host = (dest.hostname or "").lower().rstrip(".")
        if (dest.scheme not in ("https", "http") or dest.username is not None or
                dest.port not in (None, 80, 443) or not host or "\\" in dest.netloc or
                host.endswith((".localhost", ".local", ".internal", ".home.arpa")) or
                "." not in host and ":" not in host):
            return None
        records = resolver(host, dest.port or (443 if dest.scheme == "https" else 80),
                           type=socket.SOCK_STREAM)
        if not records:
            return None
        for record in records:
            address = ipaddress.ip_address(record[4][0])
            # Only fully qualified DNS names qualify. Address literals never do.
            if desktop and address in SYNTHETIC and re.fullmatch(r"(?i)([a-z0-9-]+\.)+[a-z]{2,63}", host):
                continue
            if not address.is_global or address.is_multicast or address.is_reserved:
                return None
        return host
    except (TypeError, ValueError, OSError):
        return None


class PublicAdapter(HTTPAdapter):
    def send(self, request, **kwargs):
        host = public_host(request.url, desktop=synthetic_desktop_dns())
        if not host:
            raise InvalidURL("Unverified public destination")
        if "Authorization" in request.headers and (
                host != "api.github.com" or not request.url.startswith("https://api.github.com/")):
            raise InvalidURL("Unexpected authorization destination")
        return super().send(request, **kwargs)
