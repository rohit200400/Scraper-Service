"""Path traversal protection for filesystem operations.

All storage paths must be validated through these functions to prevent
directory traversal attacks via source_name, company_name, or any other
user-supplied path component.
"""
import re
from pathlib import Path
from typing import Optional

# Whitelist pattern: only alphanumeric, dash, underscore
_SAFE_PATH_COMPONENT_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

# Forbidden path components
_FORBIDDEN_PATTERNS = [
    "..",          # Directory traversal
    "/",           # Absolute path
    "\\",          # Windows path separator
    ":",           # Drive letter (Windows)
    "%",           # URL encoding
    "\x00",        # Null byte
    "\n",          # Newline
    "\r",          # Carriage return
]


class PathTraversalError(ValueError):
    """Raised when a path component fails security validation."""
    pass


def sanitize_path_component(component: str) -> str:
    """Validate and sanitize a single path component.
    
    Args:
        component: A single path segment (no slashes)
        
    Returns:
        The sanitized component if valid
        
    Raises:
        PathTraversalError: If component contains forbidden patterns
    """
    if not isinstance(component, str):
        raise PathTraversalError(f"Path component must be string, got {type(component)}")
    
    if not component or not component.strip():
        raise PathTraversalError("Path component must not be empty or whitespace")
    
    component = component.strip()
    
    # Check against whitelist pattern first
    if not _SAFE_PATH_COMPONENT_PATTERN.match(component):
        raise PathTraversalError(
            f"Path component '{component}' contains forbidden characters. "
            f"Only alphanumeric, dash, and underscore allowed."
        )
    
    # Double-check for forbidden patterns
    for forbidden in _FORBIDDEN_PATTERNS:
        if forbidden in component:
            raise PathTraversalError(
                f"Path component '{component}' contains forbidden pattern: {forbidden!r}"
            )
    
    return component


def validate_source_name(source_name: str) -> str:
    """Validate a source identifier for safe filesystem use.
    
    Args:
        source_name: The source name (e.g., "greenhouse", "remoteok")
        
    Returns:
        The validated source name
        
    Raises:
        PathTraversalError: If validation fails
    """
    return sanitize_path_component(source_name)


def validate_company_name(company_name: str) -> str:
    """Validate a company identifier for safe filesystem use.
    
    Args:
        company_name: The company ID (e.g., "databricks", "google")
        
    Returns:
        The validated company name
        
    Raises:
        PathTraversalError: If validation fails
    """
    return sanitize_path_component(company_name)


def validate_report_name(report_name: str) -> str:
    """Validate a report identifier for safe filesystem use.
    
    Args:
        report_name: The report name (e.g., "greenhouse", "quality-report")
        
    Returns:
        The validated report name
        
    Raises:
        PathTraversalError: If validation fails
    """
    return sanitize_path_component(report_name)


def safe_path_join(base: Path, *components: str) -> Path:
    """Join path components safely, validating each component.
    
    Args:
        base: The base directory path
        *components: Safe path components to join
        
    Returns:
        The joined path
        
    Raises:
        PathTraversalError: If any component fails validation
    """
    base = Path(base)
    for component in components:
        validated = sanitize_path_component(component)
        base = base / validated
    return base

