"""End-to-end integration tests for DopplerSSHSkill with mocked Doppler API."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest
from pytest import raises

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from doppler_ssh import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode, HostConfig
from doppler_ssh.core.security import SecurityWarning


@pytest.mark.integration
class TestDopplerSSHSkillIntegration:
    """Integration tests for DopplerSSHSkill."""

    def test_skill_initialization_with_service_token(self, service_token):
        """Test skill initializes correctly with service token."""
        skill = DopplerSSHSkill(
            project="ssh-mcp-server",
            config="prod",
            mode=DopplerMode.MOUNT,
            service_token=service_token,
            mount_path="/tmp/test-secrets",
        )

        assert skill.project == "ssh-mcp-server"
        assert skill.config == "prod"
        assert skill.mode == DopplerMode.MOUNT
        assert skill.service_token == service_token
        assert skill.mount_path == "/tmp/test-secrets"

    def test_skill_initialization_from_config_file(self, temp_yaml_file, service_token):
        """Test skill can be created from config file."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill.from_config(temp_yaml_file, service_token=service_token)

            assert skill.project == "ssh-mcp-server"
            assert skill.config == "prod"
            assert skill.mode == DopplerMode.MOUNT

    def test_skill_initialization_with_env_token(self, env_vars, service_token):
        """Test skill uses DOPPLER_TOKEN from environment."""
        env_vars(DOPPLER_TOKEN=service_token)

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
            )

            assert skill.service_token == service_token

    def test_skill_initialization_missing_token_raises_error(self):
        """Test missing token raises ValueError."""
        with pytest.raises(ValueError, match="Doppler Service Token is required"):
            DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
            )

    def test_skill_personal_token_raises_warning(self, personal_token):
        """Test personal token triggers security warning."""
        with pytest.warns(SecurityWarning, match="Personal Token"):
            DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                service_token=personal_token,
            )

    def test_load_host_config_mount_mode(self, service_token, mock_host_secrets_dir):
        """Test loading host config in mount mode."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            host_config = skill.load_host_config("prod-db")

            assert host_config.name == "prod-db"
            assert host_config.password == "test-password-123"
            assert host_config.key_passphrase == "test-passphrase"
            assert host_config.sudo_password == "test-sudo-password"

    def test_load_host_config_env_mode(self, service_token, env_vars, sample_secrets):
        """Test loading host config in env mode."""
        env_vars(**sample_secrets)

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.ENV,
                service_token=service_token,
            )

            host_config = skill.load_host_config("prod-db")

            assert host_config.name == "prod-db"
            assert host_config.password == "secret-password-123"
            assert host_config.key_passphrase == "secret-passphrase"

    def test_load_multiple_hosts(
        self, service_token, mock_host_secrets_dir, mock_staging_secrets_dir
    ):
        """Test loading multiple host configs."""
        mount_path = str(mock_host_secrets_dir.parent)

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=mount_path,
            )

            host_configs = {
                "prod-db": {"host": "192.168.1.100", "port": 22, "username": "admin"},
                "staging": {"host": "192.168.1.101", "port": 22, "username": "deploy"},
            }

            result = skill.load_all_hosts(host_configs)

            assert len(result) == 2
            assert "prod-db" in result
            assert "staging" in result
            assert result["prod-db"].password == "test-password-123"
            assert result["staging"].password == "staging-password-456"

    def test_secure_clear_removes_secrets(self, service_token, mock_host_secrets_dir):
        """Test secure_clear removes secrets from memory."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            host_config = skill.load_host_config("prod-db")
            assert host_config.password == "test-password-123"

            skill.secure_clear(host_config)

            assert host_config.password is None
            assert host_config.key_passphrase is None
            assert host_config.sudo_password is None

    def test_generate_mount_template(self, service_token):
        """Test generating mount template."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            template = skill.generate_mount_template("prod-db")

            assert "prod-db" in template
            assert "PASSWORD" in template
            assert "KEY_PASSPHRASE" in template
            assert "SUDO_PASSWORD" in template
            assert "SSH_KEY" in template

    def test_validate_setup_with_mock_client(self, service_token):
        """Test validate_setup method."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            mock_projects = [
                {"name": "ssh-mcp-server", "slug": "ssh-mcp-server"},
                {"name": "other-project", "slug": "other-project"},
            ]
            skill.client.list_projects = MagicMock(return_value=mock_projects)

            result = skill.validate_setup()

            assert result["valid"] is True
            assert "projects_count" in result["info"]
            assert result["info"]["projects_count"] == 2

    def test_context_manager(self, service_token):
        """Test skill works as context manager."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            with DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path="/tmp/test-secrets",
            ) as skill:
                assert skill.project == "ssh-mcp-server"

    def test_cache_operations(self, service_token):
        """Test cache clear and stats."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.ENV,
                service_token=service_token,
                cache_ttl=60,
            )

            stats = skill.get_cache_stats()
            assert "total_accesses" in stats
            assert "ttl_seconds" in stats

            cleared = skill.clear_cache()
            assert isinstance(cleared, int)


@pytest.mark.integration
class TestDopplerSSHEdgeCases:
    """Edge case tests for DopplerSSHSkill."""

    def test_missing_host_secrets_returns_empty_config(self, service_token, mock_mount_path):
        """Test loading config for host with no secrets."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_mount_path),
            )

            host_config = skill.load_host_config("nonexistent-host")

            assert host_config.name == "nonexistent-host"
            assert host_config.password is None
            assert host_config.key_passphrase is None

    def test_partial_secrets_loading(self, service_token, mock_mount_path):
        """Test loading host with only some secrets."""
        host_dir = mock_mount_path / "PARTIAL_HOST"
        host_dir.mkdir()
        (host_dir / "PASSWORD").write_text("only-password")

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_mount_path),
            )

            host_config = skill.load_host_config("partial-host")

            assert host_config.password == "only-password"
            assert host_config.key_passphrase is None
            assert host_config.sudo_password is None

    def test_from_config_with_overrides(self, temp_yaml_file, service_token):
        """Test from_config applies overrides correctly."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill.from_config(
                temp_yaml_file,
                project="override-project",
                config="override-config",
                service_token=service_token,
            )

            assert skill.project == "override-project"
            assert skill.config == "override-config"

    def test_token_from_env_variable(self, service_token, env_vars):
        """Test token is read from environment variable."""
        env_vars(DOPPLER_TOKEN=service_token)

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.ENV,
            )

            assert skill.service_token == service_token


@pytest.fixture
def personal_token():
    """Doppler Personal Token for testing."""
    return "dp.pt.test1234567890abcdefghij"
