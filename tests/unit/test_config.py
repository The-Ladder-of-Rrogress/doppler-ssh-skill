"""Tests for core/config.py - DopplerMode, DopplerConfig, HostConfig."""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import patch, mock_open

from doppler_ssh.core.config import (
    DopplerMode,
    DopplerConfig,
    HostConfig,
)


class TestDopplerMode:
    """Tests for DopplerMode enum."""

    def test_doppler_mode_values(self):
        """Test enum values."""
        assert DopplerMode.ENV.value == "env"
        assert DopplerMode.MOUNT.value == "mount"

    def test_doppler_mode_from_string(self):
        """Test creating enum from string."""
        assert DopplerMode("env") == DopplerMode.ENV
        assert DopplerMode("mount") == DopplerMode.MOUNT

    def test_doppler_mode_invalid_value(self):
        """Test invalid value raises error."""
        with pytest.raises(ValueError):
            DopplerMode("invalid")


class TestDopplerConfig:
    """Tests for DopplerConfig dataclass."""

    def test_default_values(self):
        """Test default configuration values."""
        config = DopplerConfig()

        assert config.enabled is True
        assert config.mode == DopplerMode.MOUNT
        assert config.project == ""
        assert config.config == "dev"
        assert config.mount_path == "/run/secrets/ssh"
        assert config.mount_max_reads == 1
        assert config.service_token is None
        assert config.api_host == "https://api.doppler.com"
        assert config.timeout == 30
        assert config.cache_ttl == 300

    def test_custom_values(self):
        """Test custom configuration values."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.ENV,
            project="test-project",
            config="prod",
            mount_path="/custom/path",
            mount_max_reads=5,
            service_token="dp.st.test-token",
            api_host="https://custom.api.doppler.com",
            timeout=60,
            cache_ttl=600,
        )

        assert config.enabled is True
        assert config.mode == DopplerMode.ENV
        assert config.project == "test-project"
        assert config.config == "prod"
        assert config.mount_path == "/custom/path"
        assert config.mount_max_reads == 5
        assert config.service_token == "dp.st.test-token"
        assert config.api_host == "https://custom.api.doppler.com"
        assert config.timeout == 60
        assert config.cache_ttl == 600

    def test_from_dict_with_mode_string(self):
        """Test from_dict with mode as string."""
        data = {
            "enabled": True,
            "mode": "env",
            "project": "test-project",
            "config": "prod",
            "service_token": "dp.st.token",
        }

        config = DopplerConfig.from_dict(data)

        assert config.mode == DopplerMode.ENV

    def test_from_dict_with_mode_enum(self):
        """Test from_dict with mode as enum."""
        data = {
            "enabled": True,
            "mode": DopplerMode.MOUNT,
            "project": "test-project",
            "config": "prod",
            "service_token": "dp.st.token",
        }

        config = DopplerConfig.from_dict(data)

        assert config.mode == DopplerMode.MOUNT

    def test_from_dict_filters_unknown_fields(self):
        """Test from_dict filters unknown fields."""
        data = {
            "project": "test-project",
            "unknown_field": "should-be-filtered",
            "another_unknown": 123,
        }

        config = DopplerConfig.from_dict(data)

        assert config.project == "test-project"
        assert not hasattr(config, "unknown_field")
        assert not hasattr(config, "another_unknown")

    def test_from_yaml_file_not_found(self):
        """Test from_yaml raises error when file not found."""
        with pytest.raises(FileNotFoundError):
            DopplerConfig.from_yaml("/nonexistent/path.yaml")

    @pytest.mark.parametrize(
        "mode_str,expected_mode",
        [
            ("env", DopplerMode.ENV),
            ("mount", DopplerMode.MOUNT),
        ],
    )
    def test_from_yaml_parses_mode(self, tmp_path, mode_str, expected_mode):
        """Test from_yaml correctly parses mode."""
        yaml_content = f"""
doppler:
  enabled: true
  mode: {mode_str}
  project: test-project
  config: dev
  service_token: dp.st.token
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)

        config = DopplerConfig.from_yaml(config_file)

        assert config.mode == expected_mode

    def test_to_dict(self):
        """Test to_dict conversion."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="test-project",
            config="prod",
            mount_path="/run/secrets/ssh",
            mount_max_reads=1,
            api_host="https://api.doppler.com",
            timeout=30,
            cache_ttl=300,
            service_token="dp.st.secret",
        )

        result = config.to_dict()

        assert result["enabled"] is True
        assert result["mode"] == "mount"
        assert result["project"] == "test-project"
        assert result["config"] == "prod"
        assert "service_token" not in result

    def test_validate_passes_when_enabled(self):
        """Test validate passes when enabled with valid config."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="test-project",
            config="dev",
            service_token="dp.st.token",
        )

        config.validate()

    def test_validate_fails_without_project(self):
        """Test validate fails when project is empty."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="",
            service_token="dp.st.token",
        )

        with pytest.raises(ValueError, match="project name is required"):
            config.validate()

    def test_validate_fails_without_mount_path(self):
        """Test validate fails without mount path in mount mode."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="test-project",
            mount_path="",
            service_token="dp.st.token",
        )

        with pytest.raises(ValueError, match="Mount path is required"):
            config.validate()

    def test_validate_fails_mount_max_reads_less_than_one(self):
        """Test validate fails when mount_max_reads < 1."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="test-project",
            mount_max_reads=0,
            service_token="dp.st.token",
        )

        with pytest.raises(ValueError, match="Mount max reads must be at least 1"):
            config.validate()

    def test_validate_fails_without_token(self):
        """Test validate fails without service token."""
        config = DopplerConfig(
            enabled=True,
            mode=DopplerMode.MOUNT,
            project="test-project",
            service_token=None,
        )

        with pytest.raises(ValueError, match="Service Token is required"):
            config.validate()

    def test_validate_passes_when_disabled(self):
        """Test validate passes when disabled."""
        config = DopplerConfig(
            enabled=False,
            project="",
        )

        config.validate()


class TestHostConfig:
    """Tests for HostConfig dataclass."""

    def test_required_fields(self):
        """Test required fields."""
        config = HostConfig(
            name="test-host",
            host="192.168.1.1",
        )

        assert config.name == "test-host"
        assert config.host == "192.168.1.1"

    def test_default_values(self):
        """Test default values."""
        config = HostConfig(name="test-host", host="192.168.1.1")

        assert config.port == 22
        assert config.username == ""
        assert config.auth_type == "password"
        assert config.auth_source == "doppler"
        assert config.secret_prefix == "test-host"
        assert config.mount_name == "test-host"
        assert config.private_key_path is None
        assert config.description is None

    def test_custom_values(self):
        """Test custom values."""
        config = HostConfig(
            name="prod-db",
            host="192.168.1.100",
            port=2222,
            username="admin",
            auth_type="private_key",
            auth_source="config",
            secret_prefix="db-prod",
            mount_name="db-prod",
            private_key_path="/path/to/key",
            description="Production database server",
        )

        assert config.port == 2222
        assert config.username == "admin"
        assert config.auth_type == "private_key"
        assert config.auth_source == "config"
        assert config.secret_prefix == "db-prod"
        assert config.mount_name == "db-prod"
        assert config.private_key_path == "/path/to/key"
        assert config.description == "Production database server"

    def test_secret_properties_none_initially(self):
        """Test secret properties are None initially."""
        config = HostConfig(name="test", host="127.0.0.1")

        assert config.password is None
        assert config.key_passphrase is None
        assert config.sudo_password is None
        assert config.ssh_key is None

    def test_secret_properties_setter(self):
        """Test setting secret properties."""
        config = HostConfig(name="test", host="127.0.0.1")

        config.password = "secret-password"
        config.key_passphrase = "secret-passphrase"
        config.sudo_password = "secret-sudo"
        config.ssh_key = "secret-key-content"

        assert config.password == "secret-password"
        assert config.key_passphrase == "secret-passphrase"
        assert config.sudo_password == "secret-sudo"
        assert config.ssh_key == "secret-key-content"

    def test_clear_secrets(self):
        """Test clear_secrets method."""
        config = HostConfig(name="test", host="127.0.0.1")

        config.password = "secret-password"
        config.key_passphrase = "secret-passphrase"
        config.sudo_password = "secret-sudo"
        config.ssh_key = "secret-key-content"

        config.clear_secrets()

        assert config.password is None
        assert config.key_passphrase is None
        assert config.sudo_password is None
        assert config.ssh_key is None

    def test_has_auth_configured_password(self):
        """Test has_auth_configured with password auth."""
        config = HostConfig(name="test", host="127.0.0.1", auth_type="password")

        assert config.has_auth_configured() is False

        config.password = "secret"
        assert config.has_auth_configured() is True

    def test_has_auth_configured_private_key(self):
        """Test has_auth_configured with private_key auth."""
        config = HostConfig(name="test", host="127.0.0.1", auth_type="private_key")

        assert config.has_auth_configured() is False

        config.private_key_path = "/path/to/key"
        assert config.has_auth_configured() is True

    def test_from_dict(self):
        """Test from_dict class method."""
        data = {
            "host": "192.168.1.1",
            "port": 2222,
            "username": "admin",
            "auth_type": "private_key",
            "secret_prefix": "prod",
            "description": "Test host",
        }

        config = HostConfig.from_dict("test-host", data)

        assert config.name == "test-host"
        assert config.host == "192.168.1.1"
        assert config.port == 2222
        assert config.username == "admin"
        assert config.auth_type == "private_key"
        assert config.secret_prefix == "prod"
        assert config.description == "Test host"

    def test_to_dict_without_secrets(self):
        """Test to_dict without secrets."""
        config = HostConfig(
            name="test-host",
            host="192.168.1.1",
            username="admin",
        )

        result = config.to_dict()

        assert "name" not in result
        assert result["host"] == "192.168.1.1"
        assert result["username"] == "admin"
        assert "password" not in result

    def test_to_dict_with_secrets(self):
        """Test to_dict with secrets."""
        config = HostConfig(
            name="test-host",
            host="192.168.1.1",
        )
        config.password = "secret"

        result = config.to_dict(include_secrets=True)

        assert result["password"] == "secret"
