"""Tests for security and hardening features.

Tests for:
- Path traversal protection
- SSRF protection
- Storage safety
- Pagination safety
- URL normalization
- Company normalization
"""
import pytest

from scraper.utils.network_security import (
    SSRFError,
    is_private_ip,
    validate_hostname,
    validate_target_url,
    validate_url_scheme,
)
from scraper.utils.normalize_company import get_company_for_hashing, normalize_company
from scraper.utils.normalize_url import get_url_for_hashing, normalize_url
from scraper.utils.pagination_guard import PaginationGuard, PaginationError, validate_pagination_total
from scraper.utils.safe_path import (
    PathTraversalError,
    sanitize_path_component,
    validate_company_name,
    validate_report_name,
    validate_source_name,
)


class TestPathTraversalProtection:
    """Test path traversal prevention."""

    def test_valid_source_names(self):
        """Test that valid source names pass validation."""
        valid = ["greenhouse", "remoteok", "naukri", "source-123", "source_456"]
        for name in valid:
            assert validate_source_name(name) == name

    def test_invalid_source_names_with_dots(self):
        """Test that .. is rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("source/..")

    def test_invalid_source_names_with_slash(self):
        """Test that / is rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("source/company")

    def test_invalid_source_names_with_backslash(self):
        """Test that \\ is rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("source\\windows")

    def test_invalid_source_names_with_colon(self):
        """Test that : is rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("source:path")

    def test_invalid_source_names_with_percent(self):
        """Test that % is rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("source%2f")

    def test_invalid_source_names_empty(self):
        """Test that empty strings are rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("")

    def test_invalid_source_names_whitespace_only(self):
        """Test that whitespace-only strings are rejected."""
        with pytest.raises(PathTraversalError):
            validate_source_name("   ")

    def test_company_name_validation(self):
        """Test company name validation."""
        assert validate_company_name("google") == "google"
        assert validate_company_name("databricks-123") == "databricks-123"
        
        with pytest.raises(PathTraversalError):
            validate_company_name("../../etc/passwd")


class TestSSRFProtection:
    """Test SSRF prevention."""

    def test_allowed_schemes(self):
        """Test that http/https schemes are allowed."""
        assert validate_url_scheme("http://example.com") == "http://example.com"
        assert validate_url_scheme("https://example.com") == "https://example.com"

    def test_disallowed_schemes(self):
        """Test that other schemes are rejected."""
        with pytest.raises(SSRFError):
            validate_url_scheme("ftp://example.com")
        
        with pytest.raises(SSRFError):
            validate_url_scheme("file:///etc/passwd")
        
        with pytest.raises(SSRFError):
            validate_url_scheme("javascript:alert('xss')")

    def test_localhost_rejection(self):
        """Test that localhost is rejected."""
        with pytest.raises(SSRFError):
            validate_hostname("localhost")
        
        with pytest.raises(SSRFError):
            validate_hostname("127.0.0.1")

    def test_private_ipv4_rejection(self):
        """Test that private IPv4 ranges are rejected."""
        private_ips = [
            "10.0.0.1",
            "10.255.255.255",
            "172.16.0.0",
            "172.31.255.255",
            "192.168.1.1",
            "192.168.255.255",
        ]
        for ip in private_ips:
            assert is_private_ip(ip) is True
            with pytest.raises(SSRFError):
                validate_hostname(ip)

    def test_private_ipv6_rejection(self):
        """Test that private IPv6 ranges are rejected."""
        private_ips = ["::1", "fc00::1", "fe80::1"]
        for ip in private_ips:
            assert is_private_ip(ip) is True

    def test_public_ip_acceptance(self):
        """Test that public IPs are accepted."""
        public_ips = ["8.8.8.8", "1.1.1.1"]
        for ip in public_ips:
            assert is_private_ip(ip) is False

    def test_full_url_validation(self):
        """Test comprehensive URL validation."""
        # Valid public URLs
        assert validate_target_url("https://google.com/jobs") == "https://google.com/jobs"
        
        # Invalid - private network
        with pytest.raises(SSRFError):
            validate_target_url("http://192.168.1.1/admin")
        
        # Invalid - localhost
        with pytest.raises(SSRFError):
            validate_target_url("http://localhost:8080/")


class TestPaginationSafety:
    """Test pagination guard rails."""

    def test_pagination_guard_initialization(self):
        """Test creating pagination guard."""
        guard = PaginationGuard(max_pages=100, max_records=1000)
        assert guard.max_pages == 100
        assert guard.max_records == 1000

    def test_pagination_continues_within_limits(self):
        """Test that pagination continues when within limits."""
        guard = PaginationGuard(max_pages=10, max_records=1000)
        # Should not raise
        result = guard.should_continue_pagination(page=1, records_in_page=100)
        assert result is True

    def test_pagination_exceeds_max_pages(self):
        """Test that pagination stops at max_pages."""
        guard = PaginationGuard(max_pages=5, max_records=10000)
        # Should raise when exceeding max_pages
        with pytest.raises(PaginationError):
            guard.should_continue_pagination(page=6, records_in_page=0)

    def test_pagination_exceeds_max_records(self):
        """Test that pagination stops at max_records."""
        guard = PaginationGuard(max_pages=100, max_records=1000)
        guard.records_fetched = 900  # Set high water mark
        
        with pytest.raises(PaginationError):
            guard.should_continue_pagination(page=2, records_in_page=200)

    def test_empty_page_stops_pagination(self):
        """Test that empty page stops pagination."""
        guard = PaginationGuard()
        result = guard.check_empty_response(records_in_page=0, page=2)
        assert result is True

    def test_non_empty_page_continues_pagination(self):
        """Test that non-empty page continues pagination."""
        guard = PaginationGuard()
        result = guard.check_empty_response(records_in_page=50, page=2)
        assert result is False

    def test_validate_pagination_total(self):
        """Test totalFound validation."""
        # Valid cases
        assert validate_pagination_total(100) == 100
        assert validate_pagination_total(0) == 0
        assert validate_pagination_total(None) is None
        
        # Invalid - negative
        with pytest.raises(ValueError):
            validate_pagination_total(-1)


class TestURLNormalization:
    """Test URL normalization for dedup."""

    def test_strip_tracking_params(self):
        """Test removal of tracking parameters."""
        # UTM parameters
        url = "https://job.com/posting?id=123&utm_source=google&utm_medium=cpc"
        normalized = normalize_url(url)
        assert "utm_source" not in normalized
        assert "utm_medium" not in normalized
        assert "id=123" in normalized

    def test_strip_gclid(self):
        """Test removal of gclid (Google Click ID)."""
        url = "https://job.com/posting?id=123&gclid=abc123"
        normalized = normalize_url(url)
        assert "gclid" not in normalized
        assert "id=123" in normalized

    def test_strip_fbclid(self):
        """Test removal of fbclid (Facebook Click ID)."""
        url = "https://job.com/posting?id=123&fbclid=xyz789"
        normalized = normalize_url(url)
        assert "fbclid" not in normalized

    def test_normalize_for_hashing(self):
        """Test URL normalization for hash generation."""
        url1 = "https://jobs.stripe.com/posting/123"
        url2 = "https://JOBS.STRIPE.COM/posting/123"
        
        hash1 = get_url_for_hashing(url1)
        hash2 = get_url_for_hashing(url2)
        
        # Should normalize to same hash despite case differences
        assert hash1 == hash2

    def test_remove_fragment(self):
        """Test that fragments are removed."""
        url = "https://job.com/posting#section"
        normalized = normalize_url(url)
        assert "#" not in normalized


class TestCompanyNormalization:
    """Test company name normalization for dedup."""

    def test_remove_inc_suffix(self):
        """Test removal of Inc. suffix."""
        assert normalize_company("Google Inc.") == "google"
        assert normalize_company("Google Inc") == "google"
        assert normalize_company("Google, Inc.") == "google"

    def test_remove_corp_suffix(self):
        """Test removal of Corp. suffix."""
        assert normalize_company("Microsoft Corporation") == "microsoft"
        assert normalize_company("Microsoft Corp.") == "microsoft"

    def test_remove_ltd_suffix(self):
        """Test removal of Ltd. suffix."""
        assert normalize_company("Stripe Ltd.") == "stripe"
        assert normalize_company("Stripe Limited") == "stripe"

    def test_remove_llc_suffix(self):
        """Test removal of LLC suffix."""
        assert normalize_company("Company LLC") == "company"
        assert normalize_company("Company L.L.C.") == "company"

    def test_lowercase(self):
        """Test that company names are lowercased."""
        assert normalize_company("AMAZON") == "amazon"
        assert normalize_company("AmaZon") == "amazon"

    def test_whitespace_normalization(self):
        """Test whitespace is normalized."""
        assert normalize_company("  Google  Inc  ") == "google"
        assert normalize_company("Google\t\tInc") == "google"

    def test_company_normalization_for_hashing(self):
        """Test company normalization for hash generation."""
        company1 = "Google Inc."
        company2 = "GOOGLE INC"
        company3 = "Google, Inc."
        
        hash1 = get_company_for_hashing(company1)
        hash2 = get_company_for_hashing(company2)
        hash3 = get_company_for_hashing(company3)
        
        # Should all normalize to same hash
        assert hash1 == hash2 == hash3
