"""Tests for core/security.py - SecurityManager, SecurityError, SecurityWarning."""

from __future__ import annotations

import warnings

import pytest

from doppler_ssh.core.security import (
    SecurityManager,
    SecurityError,
    SecurityWarning,
)


class TestSecurityError:
    """Tests for SecurityError exception."""

    def test_security_error_is_exception(self):
        """Test SecurityError is an Exception subclass."""
        with pytest.raises(SecurityError):
            raise SecurityError("test error")


class TestSecurityWarning:
    """Tests for SecurityWarning warning."""

    def test_security_warning_is_warning(self):
        """Test SecurityWarning is a Warning subclass."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            warnings.warn("test warning", SecurityWarning)
            assert len(w) == 1
            assert issubclass(w[0].category, SecurityWarning)


class TestSecurityManager:
    """Tests for SecurityManager class."""

    def test_init_default_logger(self):
        """Test initialization with default logger."""
        manager = SecurityManager()
        assert manager.logger is not None

    def test_init_custom_logger(self, mock_logger):
        """Test initialization with custom logger."""
        manager = SecurityManager(logger=mock_logger)
        assert manager.logger == mock_logger

    @pytest.mark.parametrize(
        "secret_name,should_pass",
        [
            ("SSHMCP_HOST_PROD_PASSWORD", True),
            ("SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE", True),
            ("SSH_KEY", True),
            ("VALID_SECRET_NAME", True),
        ],
    )
    def test_validate_secret_name_valid(self, secret_name, should_pass):
        """Test validate_secret_name with valid names."""
        manager = SecurityManager()
        if should_pass:
            assert manager.validate_secret_name(secret_name) is True
        else:
            with pytest.raises(SecurityError):
                manager.validate_secret_name(secret_name)

    @pytest.mark.parametrize(
        "dangerous_name",
        [
            "SSHMCP_HOST_LD_PRELOAD_PASSWORD",
            "SSH_LD_LIBRARY_PATH_ATTACK",
            "MY_SECRET_LD_PRELOAD",
            "HOST_DYLD_INSERT_LIBRARIES_TEST",
            "SECRET_PROMPT_COMMAND",
        ],
    )
    def test_validate_secret_name_dangerous(self, dangerous_name):
        """Test validate_secret_name rejects dangerous names."""
        manager = SecurityManager()

        with pytest.raises(SecurityError, match="dangerous substring"):
            manager.validate_secret_name(dangerous_name)

    def test_validate_token_type_service_token(self, service_token):
        """Test validate_token_type with Service Token."""
        manager = SecurityManager()

        token_type = manager.validate_token_type(service_token)

        assert token_type == "Service Token"

    def test_validate_token_type_personal_token(self, personal_token):
        """Test validate_token_type with Personal Token."""
        manager = SecurityManager()

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")

            token_type = manager.validate_token_type(personal_token)

            assert token_type == "Personal Token"
            assert len(w) == 1
            assert issubclass(w[0].category, SecurityWarning)

    def test_validate_token_type_cli_token(self, cli_token):
        """Test validate_token_type with CLI Token."""
        manager = SecurityManager()

        token_type = manager.validate_token_type(cli_token)

        assert token_type == "CLI Token"

    def test_validate_token_type_empty(self):
        """Test validate_token_type raises error for empty token."""
        manager = SecurityManager()

        with pytest.raises(ValueError, match="Token is empty"):
            manager.validate_token_type("")

    def test_validate_token_type_invalid_format(self):
        """Test validate_token_type raises error for invalid format."""
        manager = SecurityManager()

        with pytest.raises(ValueError, match="Invalid Doppler Token format"):
            manager.validate_token_type("invalid-token")

    def test_secure_clear_string(self):
        """Test secure_clear_string method."""
        manager = SecurityManager()

        manager.secure_clear_string("test-string")

    def test_secure_clear_dict(self):
        """Test secure_clear_dict method."""
        manager = SecurityManager()

        secrets = {
            "password": "secret-password",
            "key": "secret-key",
        }

        manager.secure_clear_dict(secrets)

        assert secrets["password"] is None
        assert secrets["key"] is None

    def test_secure_clear_dict_non_string_values(self):
        """Test secure_clear_dict handles non-string values."""
        manager = SecurityManager()

        data = {
            "count": 123,
            "flag": True,
        }

        manager.secure_clear_dict(data)

        assert data["count"] is None
        assert data["flag"] is None

    def test_secure_clear_list(self):
        """Test secure_clear_list method."""
        manager = SecurityManager()

        secrets = ["secret1", "secret2", "secret3"]

        manager.secure_clear_list(secrets)

        assert all(v is None for v in secrets)

    @pytest.mark.parametrize(
        "secret,visible_chars,expected",
        [
            ("my-secret-password", 2, "my***rd"),
            ("short", 2, "sh***rt"),
            ("a", 2, "***"),
            ("", 2, ""),
        ],
    )
    def test_mask_secret(self, secret, visible_chars, expected):
        """Test mask_secret method."""
        manager = SecurityManager()

        result = manager.mask_secret(secret, visible_chars)

        assert result == expected

    def test_mask_secret_long_secret(self):
        """Test mask_secret with long secret."""
        manager = SecurityManager()

        secret = "very-long-secret-value-123456789"
        result = manager.mask_secret(secret, 2)

        assert result.startswith("ve")
        assert result.endswith("89")
        assert "***" in result

    @pytest.mark.parametrize(
        "text,secrets,expected",
        [
            ("password is secret123", {"password": "secret123"}, "password is se***23"),
            ("token=abc123", {"token": "abc123"}, "token=ab***23"),
            ("no secrets here", {"password": "secret"}, "no secrets here"),
        ],
    )
    def test_mask_secrets_in_logs(self, text, secrets, expected):
        """Test mask_secrets_in_logs method."""
        manager = SecurityManager()

        result = manager.mask_secrets_in_logs(text, secrets)

        assert result == expected

    def test_redact_sensitive_patterns_password(self):
        """Test redact_sensitive_patterns with password."""
        manager = SecurityManager()

        text = "password=my-secret-password"
        result = manager.redact_sensitive_patterns(text)

        assert "password=***REDACTED***" in result

    def test_redact_sensitive_patterns_token(self):
        """Test redact_sensitive_patterns with token."""
        manager = SecurityManager()

        text = "token=abc123def456"
        result = manager.redact_sensitive_patterns(text)

        assert "token=***REDACTED***" in result

    def test_redact_sensitive_patterns_private_key(self):
        """Test redact_sensitive_patterns with private key."""
        manager = SecurityManager()

        text = "private_key=ssh-rsa AAAA..."
        result = manager.redact_sensitive_patterns(text)

        assert "private_key=***REDACTED***" in result

    def test_redact_sensitive_patterns_multiple(self):
        """Test redact_sensitive_patterns with multiple patterns."""
        manager = SecurityManager()

        text = "password=pwd123 token=tok456"
        result = manager.redact_sensitive_patterns(text)

        assert "password=***REDACTED***" in result
        assert "token=***REDACTED***" in result

    def test_log_access(self, mock_logger):
        """Test log_access method."""
        manager = SecurityManager(logger=mock_logger)

        manager.log_access("test-host", "password")

        mock_logger.info.assert_called_once()

    def test_log_access_with_user(self, mock_logger):
        """Test log_access with user parameter."""
        manager = SecurityManager(logger=mock_logger)

        manager.log_access("test-host", "password", user="test-user")

        mock_logger.info.assert_called_once()

    @pytest.mark.parametrize(
        "algorithm,expected_length",
        [
            ("sha256", 64),
            ("sha512", 128),
            ("md5", 32),
        ],
    )
    def test_hash_secret(self, algorithm, expected_length):
        """Test hash_secret method."""
        manager = SecurityManager()

        result = manager.hash_secret("test-secret", algorithm)

        assert len(result) == expected_length

    def test_hash_secret_unsupported_algorithm(self):
        """Test hash_secret raises error for unsupported algorithm."""
        manager = SecurityManager()

        with pytest.raises(ValueError, match="Unsupported hash algorithm"):
            manager.hash_secret("test-secret", "unsupported")

    def test_generate_secure_id_default_length(self):
        """Test generate_secure_id with default length."""
        manager = SecurityManager()

        result = manager.generate_secure_id()

        assert len(result) == 16

    def test_generate_secure_id_custom_length(self):
        """Test generate_secure_id with custom length."""
        manager = SecurityManager()

        result = manager.generate_secure_id(32)

        assert len(result) == 32

    def test_generate_secure_id_uniqueness(self):
        """Test generate_secure_id generates unique IDs."""
        manager = SecurityManager()

        ids = [manager.generate_secure_id() for _ in range(100)]

        assert len(set(ids)) == 100


class TestSecurityManagerDangerousEnvVars:
    """Tests for dangerous environment variables detection."""

    def test_dangerous_env_vars_linux(self):
        """Test detection of Linux dangerous env vars."""
        manager = SecurityManager()

        dangerous_names = [
            "LD_PRELOAD",
            "LD_LIBRARY_PATH",
            "LD_AUDIT",
            "LD_PROFILE",
            "PROMPT_COMMAND",
            "BASH_ENV",
            "ENV",
        ]

        for name in dangerous_names:
            with pytest.raises(SecurityError):
                manager.validate_secret_name(f"SECRET_{name}_ATTACK")

    def test_dangerous_env_vars_macos(self):
        """Test detection of macOS dangerous env vars."""
        manager = SecurityManager()

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_DYLD_INSERT_LIBRARIES_ATTACK")

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_DYLD_LIBRARY_PATH_ATTACK")

    def test_dangerous_env_vars_windows(self):
        """Test detection of Windows dangerous env vars."""
        manager = SecurityManager()

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_WINDIR_ATTACK")

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_SYSTEMROOT_ATTACK")

    def test_dangerous_env_vars_python(self):
        """Test detection of Python dangerous env vars."""
        manager = SecurityManager()

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_PYTHONPATH_ATTACK")

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_PYTHONSTARTUP_ATTACK")

    def test_dangerous_env_vars_nodejs(self):
        """Test detection of Node.js dangerous env vars."""
        manager = SecurityManager()

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_NODE_OPTIONS_ATTACK")

    def test_dangerous_env_vars_java(self):
        """Test detection of Java dangerous env vars."""
        manager = SecurityManager()

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET_JAVA_TOOL_OPTIONS_ATTACK")

        with pytest.raises(SecurityError):
            manager.validate_secret_name("SECRET__JAVA_OPTIONS_ATTACK")
