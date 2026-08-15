"""Pagination guard rails to prevent infinite loops and unbounded data fetching."""
from typing import Optional


class PaginationError(Exception):
    """Raised when pagination limits are exceeded."""
    pass


class PaginationGuard:
    """Enforces pagination bounds to prevent infinite loops and memory exhaustion.
    
    Every scraper should use this to track pagination state and enforce limits.
    """
    
    # Global defaults - can be overridden per source
    DEFAULT_MAX_PAGES = 500
    DEFAULT_MAX_RECORDS = 100_000
    
    def __init__(self, max_pages: Optional[int] = None, max_records: Optional[int] = None):
        """Initialize pagination guard with configurable limits.
        
        Args:
            max_pages: Maximum number of pages to fetch (default: 500)
            max_records: Maximum total records to fetch (default: 100,000)
        """
        self.max_pages = max_pages if max_pages is not None else self.DEFAULT_MAX_PAGES
        self.max_records = max_records if max_records is not None else self.DEFAULT_MAX_RECORDS
        
        if self.max_pages < 1:
            raise ValueError(f"max_pages must be >= 1, got {self.max_pages}")
        if self.max_records < 1:
            raise ValueError(f"max_records must be >= 1, got {self.max_records}")
        
        self.pages_fetched = 0
        self.records_fetched = 0
    
    def should_continue_pagination(self, page: int, records_in_page: int) -> bool:
        """Check if pagination should continue.
        
        Args:
            page: Current page number (1-indexed)
            records_in_page: Number of records in current page
            
        Returns:
            True if pagination should continue, False if limits exceeded
            
        Raises:
            PaginationError: If limits are exceeded
        """
        self.pages_fetched = page
        self.records_fetched += records_in_page
        
        if page > self.max_pages:
            raise PaginationError(
                f"Pagination exceeded max_pages limit: {page} > {self.max_pages}"
            )
        
        if self.records_fetched > self.max_records:
            raise PaginationError(
                f"Pagination exceeded max_records limit: {self.records_fetched} > {self.max_records}"
            )
        
        # Continue if we haven't hit limits
        return True
    
    def check_empty_response(self, records_in_page: int, page: int) -> bool:
        """Check if we should stop pagination on empty response.
        
        Args:
            records_in_page: Number of records in current page
            page: Current page number
            
        Returns:
            True if pagination should stop (empty page), False to continue
        """
        # Empty page = end of results
        if records_in_page == 0:
            return True
        
        # If we got records, continue
        return False


def validate_pagination_total(total_found: Optional[int]) -> Optional[int]:
    """Validate totalFound/total_count from API response.
    
    Some APIs return:
    - None/missing: Can't validate
    - Negative numbers: Invalid
    - Zero: Valid (empty result set)
    - Positive numbers: Valid
    
    Args:
        total_found: The total count from API
        
    Returns:
        The validated total, or None if invalid
        
    Raises:
        ValueError: If total_found is negative
    """
    if total_found is None:
        return None
    
    try:
        total = int(total_found)
    except (ValueError, TypeError):
        # Can't parse, return None (unknown total)
        return None
    
    if total < 0:
        raise ValueError(
            f"Invalid total_found: {total_found}. "
            f"Expected non-negative integer."
        )
    
    return total


def calculate_offset(page: int, page_size: int, is_zero_indexed: bool = False) -> int:
    """Calculate offset for offset-based pagination.
    
    Args:
        page: Page number (1-indexed by default)
        page_size: Items per page
        is_zero_indexed: If True, page is 0-indexed
        
    Returns:
        The offset value for the API call
    """
    if page_size < 1:
        raise ValueError(f"page_size must be >= 1, got {page_size}")
    
    if is_zero_indexed:
        return page * page_size
    else:
        return (page - 1) * page_size
