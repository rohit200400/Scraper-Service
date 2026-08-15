"""Network security for SSRF prevention.

All outbound HTTP requests must be validated through these functions to prevent
Server-Side Request Forgery (SSRF) attacks targeting internal networks.
"""
import ipaddress
import re
from typing import Optional
from urllib.parse import urlparse


class SSRFError(ValueError):
    """Raised when a URL or hostname fails security validation."""
    pass


# Allowed URL schemes
_ALLOWED_SCHEMES = frozenset({"http", "https"})

# Private/reserved IP ranges (RFC 1918 + related)
_PRIVATE_IP_RANGES = [
    ipaddress.IPv4Network("10.0.0.0/8"),           # Private
    ipaddress.IPv4Network("172.16.0.0/12"),        # Private
    ipaddress.IPv4Network("192.168.0.0/16"),       # Private
    ipaddress.IPv4Network("127.0.0.0/8"),          # Loopback
    ipaddress.IPv4Network("169.254.0.0/16"),       # Link-local
    ipaddress.IPv4Network("0.0.0.0/8"),            # This network
    ipaddress.IPv4Network("224.0.0.0/4"),          # Multicast
    ipaddress.IPv4Network("240.0.0.0/4"),          # Reserved
]

_PRIVATE_IPV6_RANGES = [
    ipaddress.IPv6Network("::1/128"),              # Loopback
    ipaddress.IPv6Network("fc00::/7"),             # Unique local
    ipaddress.IPv6Network("fe80::/10"),            # Link-local
    ipaddress.IPv6Network("::/128"),               # Unspecified
    ipaddress.IPv6Network("::ffff:127.0.0.1/128"), # IPv4-mapped loopback
]

# Dangerous hostnames
_FORBIDDEN_HOSTNAMES = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "::",
}


def is_private_ip(ip_str: str) -> bool:
    """Check if an IP address is in a private/reserved range.
    
    Args:
        ip_str: IP address string (IPv4 or IPv6)
        
    Returns:
        True if the IP is private/reserved, False otherwise
    """
    try:
        ip = ipaddress.ip_address(ip_str)
        
        if isinstance(ip, ipaddress.IPv4Address):
            return any(ip in net for net in _PRIVATE_IP_RANGES)
        else:  # IPv6
            return any(ip in net for net in _PRIVATE_IPV6_RANGES)
    except ValueError:
        # Not a valid IP address
        return False


def validate_hostname(hostname: str) -> str:
    """Validate that a hostname is safe to connect to.
    
    Args:
        hostname: The hostname/domain to validate
        
    Returns:
        The validated hostname
        
    Raises:
        SSRFError: If the hostname is unsafe
    """
    if not hostname or not isinstance(hostname, str):
        raise SSRFError(f"Invalid hostname: {hostname!r}")
    
    hostname_lower = hostname.lower().strip()
    
    # Check against forbidden list
    if hostname_lower in _FORBIDDEN_HOSTNAMES:
        raise SSRFError(f"Hostname '{hostname}' is forbidden (localhost/internal)")
    
    # Try to parse as IP address
    try:
        ip = ipaddress.ip_address(hostname_lower)
        if is_private_ip(str(ip)):
            raise SSRFError(
                f"Hostname '{hostname}' resolves to private IP {ip} - SSRF protection"
            )
        return hostname
    except ValueError:
        # Not an IP address, assume it's a domain name
        # We can't do DNS resolution here without hitting the actual network
        # But we can reject obviously dangerous patterns
        pass
    
    # Reject hostnames that look like IP addresses in other formats
    if re.match(r"^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$", hostname_lower):
        try:
            ip = ipaddress.ip_address(hostname_lower)
            if is_private_ip(str(ip)):
                raise SSRFError(f"Hostname '{hostname}' is a private IPv4 - SSRF protection")
        except ValueError:
            raise SSRFError(f"Invalid IP address: {hostname}")
    
    return hostname


def validate_url_scheme(url: str) -> str:
    """Validate that a URL uses an allowed scheme.
    
    Args:
        url: The URL to validate
        
    Returns:
        The URL if valid
        
    Raises:
        SSRFError: If the scheme is not allowed
    """
    if not url or not isinstance(url, str):
        raise SSRFError(f"Invalid URL: {url!r}")
    
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        
        if not scheme:
            raise SSRFError(f"URL '{url}' has no scheme")
        
        if scheme not in _ALLOWED_SCHEMES:
            raise SSRFError(
                f"URL scheme '{scheme}' not allowed. Only {_ALLOWED_SCHEMES} permitted."
            )
        
        return url
    except Exception as e:
        raise SSRFError(f"Failed to validate URL '{url}': {e}")


def validate_target_url(url: str) -> str:
    """Comprehensive validation of a target URL for SSRF safety.
    
    Performs:
    - Scheme validation (http/https only)
    - Hostname validation (no private IPs)
    - Format validation
    
    Args:
        url: The URL to validate
        
    Returns:
        The validated URL
        
    Raises:
        SSRFError: If validation fails
    """
    if not url or not isinstance(url, str):
        raise SSRFError(f"Invalid URL: {url!r}")
    
    # Validate scheme
    validate_url_scheme(url)
    
    try:
        parsed = urlparse(url)
    except Exception as e:
        raise SSRFError(f"Failed to parse URL '{url}': {e}")
    
    if not parsed.netloc:
        raise SSRFError(f"URL '{url}' has no hostname")
    
    # Extract hostname (may include port)
    # netloc can be "hostname:port"
    hostname = parsed.hostname
    if not hostname:
        raise SSRFError(f"URL '{url}' has invalid hostname")
    
    # Validate the hostname
    validate_hostname(hostname)
    
    return url
