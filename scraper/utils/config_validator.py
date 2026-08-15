"""Configuration validation and startup checks.

Validates all configuration before the system starts to prevent silent failures.
"""
from pathlib import Path
from typing import Dict, List, Optional, Set

from config.companies import get_enabled_companies, load_companies_config
from config.source_config import load_source_config
from config.settings import get_settings
from scraper.utils.logger import logger
from scraper.utils.network_security import SSRFError, validate_target_url
from scraper.utils.safe_path import PathTraversalError, validate_source_name


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""
    pass


def validate_settings() -> bool:
    """Validate global settings from environment/config.
    
    Returns:
        True if valid
        
    Raises:
        ConfigValidationError: If validation fails
    """
    try:
        settings = get_settings()
        
        if settings.max_workers < 1:
            raise ConfigValidationError(f"max_workers must be >= 1, got {settings.max_workers}")
        
        if settings.request_timeout < 1:
            raise ConfigValidationError(f"request_timeout must be >= 1, got {settings.request_timeout}")
        
        if settings.max_retries < 0:
            raise ConfigValidationError(f"max_retries must be >= 0, got {settings.max_retries}")
        
        if settings.max_response_bytes < 1:
            raise ConfigValidationError(
                f"max_response_bytes must be >= 1, got {settings.max_response_bytes}"
            )
        
        if not settings.storage_root:
            raise ConfigValidationError("storage_root not configured")
        
        logger.info("settings_validation_passed")
        return True
    
    except ConfigValidationError:
        raise
    except Exception as e:
        raise ConfigValidationError(f"Failed to validate settings: {e}")


def validate_source_config() -> bool:
    """Validate sources.yaml configuration.
    
    Returns:
        True if valid
        
    Raises:
        ConfigValidationError: If validation fails
    """
    try:
        config = load_source_config()
        
        for source_name, override in config.sources.items():
            # Validate source name
            try:
                validate_source_name(source_name)
            except PathTraversalError as e:
                raise ConfigValidationError(f"Invalid source name '{source_name}': {e}")
            
            # Validate numeric fields
            if override.request_timeout is not None and override.request_timeout < 1:
                raise ConfigValidationError(
                    f"Source '{source_name}': request_timeout must be >= 1"
                )
            
            if override.max_retries is not None and override.max_retries < 0:
                raise ConfigValidationError(
                    f"Source '{source_name}': max_retries must be >= 0"
                )
            
            if override.max_response_bytes is not None and override.max_response_bytes < 1:
                raise ConfigValidationError(
                    f"Source '{source_name}': max_response_bytes must be >= 1"
                )
            
            if override.concurrency_weight is not None and override.concurrency_weight < 1:
                raise ConfigValidationError(
                    f"Source '{source_name}': concurrency_weight must be >= 1"
                )
            
            if override.pages is not None and override.pages < 1:
                raise ConfigValidationError(
                    f"Source '{source_name}': pages must be >= 1"
                )
            
            if override.results_per_page is not None and override.results_per_page < 1:
                raise ConfigValidationError(
                    f"Source '{source_name}': results_per_page must be >= 1"
                )
        
        logger.info("source_config_validation_passed")
        return True
    
    except ConfigValidationError:
        raise
    except Exception as e:
        raise ConfigValidationError(f"Failed to validate source config: {e}")


def validate_companies_config() -> bool:
    """Validate companies.yaml configuration.
    
    Returns:
        True if valid
        
    Raises:
        ConfigValidationError: If validation fails
    """
    try:
        config = load_companies_config()
        seen_company_ids: Set[str] = set()
        
        for company_id, company_cfg in config.companies.items():
            # Validate company ID
            try:
                validate_source_name(company_id)
            except PathTraversalError as e:
                raise ConfigValidationError(f"Invalid company ID '{company_id}': {e}")
            
            # Check for duplicates
            if company_id in seen_company_ids:
                raise ConfigValidationError(f"Duplicate company ID: '{company_id}'")
            seen_company_ids.add(company_id)
            
            # Only validate enabled companies
            if not company_cfg.enabled:
                continue
            
            # Validate source type
            if company_cfg.source_type not in ("ats", "career_page"):
                raise ConfigValidationError(
                    f"Company '{company_id}': invalid source_type '{company_cfg.source_type}'"
                )
            
            # Validate ATS-specific config
            if company_cfg.source_type == "ats":
                if not company_cfg.ats:
                    raise ConfigValidationError(
                        f"Company '{company_id}': source_type is 'ats' but ats provider not specified"
                    )
                
                # Supported ATS providers
                supported_ats = {"greenhouse", "lever", "workday", "ashby", "smartrecruiters"}
                if company_cfg.ats not in supported_ats:
                    raise ConfigValidationError(
                        f"Company '{company_id}': unsupported ATS provider '{company_cfg.ats}'. "
                        f"Supported: {supported_ats}"
                    )
            
            # Validate career page config
            elif company_cfg.source_type == "career_page":
                if not company_cfg.careers_url:
                    raise ConfigValidationError(
                        f"Company '{company_id}': source_type is 'career_page' but careers_url not specified"
                    )
                
                # Validate URL
                try:
                    validate_target_url(company_cfg.careers_url)
                except SSRFError as e:
                    raise ConfigValidationError(
                        f"Company '{company_id}': invalid careers_url: {e}"
                    )
            
            # Validate timeouts
            if company_cfg.request_timeout is not None and company_cfg.request_timeout < 1:
                raise ConfigValidationError(
                    f"Company '{company_id}': request_timeout must be >= 1"
                )
            
            if company_cfg.max_retries is not None and company_cfg.max_retries < 0:
                raise ConfigValidationError(
                    f"Company '{company_id}': max_retries must be >= 0"
                )
            
            if company_cfg.max_response_bytes is not None and company_cfg.max_response_bytes < 1:
                raise ConfigValidationError(
                    f"Company '{company_id}': max_response_bytes must be >= 1"
                )
        
        logger.info("companies_config_validation_passed")
        return True
    
    except ConfigValidationError:
        raise
    except Exception as e:
        raise ConfigValidationError(f"Failed to validate companies config: {e}")


def validate_all_config() -> bool:
    """Run all configuration validations.
    
    Returns:
        True if all validations pass
        
    Raises:
        ConfigValidationError: If any validation fails
    """
    try:
        validate_settings()
        validate_source_config()
        validate_companies_config()
        logger.info("all_config_validation_passed")
        return True
    except ConfigValidationError as e:
        logger.bind(error=str(e)).error("config_validation_failed")
        raise
