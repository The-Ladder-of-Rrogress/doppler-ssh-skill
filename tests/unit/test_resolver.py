"""Tests for core/resolver.py - SecretResolver."""

from __future__ import annotations

import pytest

from doppler_ssh.core.resolver import SecretResolver


class TestSecretResolver:
    """Tests for SecretResolver class."""

    def test_default_values(self):
        """Test default initialization."""
        resolver = SecretResolver()

        assert resolver.PREFIX == "SSHMCP_HOST"
        assert "password" in resolver.SECRET_TYPES
        assert "key_passphrase" in resolver.SECRET_TYPES
        assert "sudo_password" in resolver.SECRET_TYPES
        assert "ssh_key" in resolver.SECRET_TYPES

    @pytest.mark.parametrize(
        "input_name,expected",
        [
            ("prod-db-01", "PROD_DB_01"),
            ("web-server", "WEB_SERVER"),
            ("my-host_01", "MY_HOST_01"),
            ("192.168.1.1", "192_168_1_1"),
            ("UPPERCASE", "UPPERCASE"),
            ("lowercase", "LOWERCASE"),
            ("mixed-Case-Name", "MIXED_CASE_NAME"),
            ("with-dots.in.name", "WITH_DOTS_IN_NAME"),
            ("multiple   spaces", "MULTIPLE_SPACES"),
            ("/path/to/file", "PATH_TO_FILE"),
        ],
    )
    def test_normalize_name(self, input_name, expected):
        """Test normalize_name method."""
        result = SecretResolver.normalize_name(input_name)

        assert result == expected

    def test_normalize_name_strips_leading_underscores(self):
        """Test normalize_name strips leading underscores."""
        result = SecretResolver.normalize_name("-host")

        assert result == "HOST"

    def test_normalize_name_strips_trailing_underscores(self):
        """Test normalize_name strips trailing underscores."""
        result = SecretResolver.normalize_name("host-")

        assert result == "HOST"

    def test_normalize_name_merges_multiple_underscores(self):
        """Test normalize_name merges multiple underscores."""
        result = SecretResolver.normalize_name("host___name")

        assert result == "HOST_NAME"

    @pytest.mark.parametrize(
        "host_name,secret_type,expected",
        [
            ("prod-db", "password", "SSHMCP_HOST_PROD_DB_PASSWORD"),
            ("prod-db", "key_passphrase", "SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE"),
            ("prod-db", "sudo_password", "SSHMCP_HOST_PROD_DB_SUDO_PASSWORD"),
            ("prod-db", "ssh_key", "SSHMCP_HOST_PROD_DB_SSH_KEY"),
            ("web-server", "password", "SSHMCP_HOST_WEB_SERVER_PASSWORD"),
        ],
    )
    def test_build_secret_name(self, host_name, secret_type, expected):
        """Test build_secret_name method."""
        resolver = SecretResolver()

        result = resolver.build_secret_name(host_name, secret_type)

        assert result == expected

    def test_build_secret_name_normalizes_host(self):
        """Test build_secret_name normalizes host name."""
        resolver = SecretResolver()

        result = resolver.build_secret_name("prod-db-01", "password")

        assert "PROD_DB_01" in result

    def test_build_secret_name_unsupported_type(self):
        """Test build_secret_name raises error for unsupported type."""
        resolver = SecretResolver()

        with pytest.raises(ValueError, match="Unsupported secret type"):
            resolver.build_secret_name("host", "unsupported-type")

    @pytest.mark.parametrize(
        "secret_name,expected_host,expected_type",
        [
            ("SSHMCP_HOST_PROD_DB_PASSWORD", "prod-db", "password"),
            ("SSHMCP_HOST_WEB_SERVER_KEY_PASSPHRASE", "web-server", "key_passphrase"),
            ("SSHMCP_HOST_DB_SUDO_PASSWORD", "db", "sudo_password"),
            ("SSHMCP_HOST_SERVER_SSH_KEY", "server", "ssh_key"),
        ],
    )
    def test_parse_secret_name(self, secret_name, expected_host, expected_type):
        """Test parse_secret_name method."""
        resolver = SecretResolver()

        host, secret_type = resolver.parse_secret_name(secret_name)

        assert host == expected_host
        assert secret_type == expected_type

    def test_parse_secret_name_invalid_format(self):
        """Test parse_secret_name raises error for invalid format."""
        resolver = SecretResolver()

        with pytest.raises(ValueError, match="Invalid secret name format"):
            resolver.parse_secret_name("INVALID_NAME")

    def test_parse_secret_name_unknown_type(self):
        """Test parse_secret_name raises error for unknown type."""
        resolver = SecretResolver()

        with pytest.raises(ValueError, match="Unknown secret type"):
            resolver.parse_secret_name("SSHMCP_HOST_HOST_UNKNOWN")

    def test_get_all_secret_names(self):
        """Test get_all_secret_names method."""
        resolver = SecretResolver()

        result = resolver.get_all_secret_names("prod-db")

        assert len(result) == 4
        assert result["password"] == "SSHMCP_HOST_PROD_DB_PASSWORD"
        assert result["key_passphrase"] == "SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE"
        assert result["sudo_password"] == "SSHMCP_HOST_PROD_DB_SUDO_PASSWORD"
        assert result["ssh_key"] == "SSHMCP_HOST_PROD_DB_SSH_KEY"

    def test_is_valid_secret_name_true(self):
        """Test is_valid_secret_name returns True for valid names."""
        resolver = SecretResolver()

        assert resolver.is_valid_secret_name("SSHMCP_HOST_PROD_DB_PASSWORD") is True

    def test_is_valid_secret_name_false(self):
        """Test is_valid_secret_name returns False for invalid names."""
        resolver = SecretResolver()

        assert resolver.is_valid_secret_name("INVALID_NAME") is False

    def test_extract_host_from_name(self):
        """Test extract_host_from_name method."""
        resolver = SecretResolver()

        host = resolver.extract_host_from_name("SSHMCP_HOST_PROD_DB_PASSWORD")

        assert host == "prod-db"

    def test_extract_host_from_name_complex(self):
        """Test extract_host_from_name with complex host name."""
        resolver = SecretResolver()

        host = resolver.extract_host_from_name("SSHMCP_HOST_WEB_SERVER_KEY_PASSPHRASE")

        assert host == "web-server"


class TestSecretResolverSecretTypes:
    """Tests for secret types constants."""

    def test_secret_types_values(self):
        """Test secret types have correct values."""
        assert SecretResolver.SECRET_TYPES["password"] == "PASSWORD"
        assert SecretResolver.SECRET_TYPES["key_passphrase"] == "KEY_PASSPHRASE"
        assert SecretResolver.SECRET_TYPES["sudo_password"] == "SUDO_PASSWORD"
        assert SecretResolver.SECRET_TYPES["ssh_key"] == "SSH_KEY"


class TestSecretResolverRoundTrip:
    """Tests for round-trip operations."""

    def test_build_then_parse(self):
        """Test building secret name and parsing it back."""
        resolver = SecretResolver()

        host_name = "prod-db"
        secret_type = "password"

        secret_name = resolver.build_secret_name(host_name, secret_type)
        parsed_host, parsed_type = resolver.parse_secret_name(secret_name)

        assert parsed_host == host_name
        assert parsed_type == secret_type

    def test_normalize_and_build(self):
        """Test normalizing and building."""
        resolver = SecretResolver()

        raw_host = "my-host-01"
        normalized = resolver.normalize_name(raw_host)
        secret_name = resolver.build_secret_name(raw_host, "password")

        assert normalized in secret_name

    def test_multiple_hosts(self):
        """Test with multiple different hosts."""
        resolver = SecretResolver()

        hosts = ["prod-db", "staging-server", "dev-machine"]

        for host in hosts:
            names = resolver.get_all_secret_names(host)
            for secret_type, secret_name in names.items():
                parsed_host, parsed_type = resolver.parse_secret_name(secret_name)
                assert parsed_host == host
                assert parsed_type == secret_type
