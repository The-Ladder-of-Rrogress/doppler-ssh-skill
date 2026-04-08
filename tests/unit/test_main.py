"""Tests for main.py - DopplerSSHSkill."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from doppler_ssh.main import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode


class TestDopplerSSHSkill:
    """Tests for DopplerSSHSkill class."""

    @patch("doppler_ssh.main.DopplerClient")
    def test_init_default_values(self, mock_client_cls, service_token):
        """Test initialization with default values."""
        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        assert skill.project == "test-project"
        assert skill.config == "dev"
        assert skill.mode == DopplerMode.MOUNT
        assert skill.mount_path == "/run/secrets/ssh"
        assert skill.mount_max_reads == 1
        assert skill.timeout == 30
        assert skill.cache_ttl == 300

    @patch("doppler_ssh.main.DopplerClient")
    def test_init_custom_values(self, mock_client_cls, service_token):
        """Test initialization with custom values."""
        skill = DopplerSSHSkill(
            project="test-project",
            config="prod",
            mode=DopplerMode.ENV,
            mount_path="/custom/path",
            mount_max_reads=5,
            api_host="https://custom.api.doppler.com",
            timeout=60,
            cache_ttl=600,
            service_token=service_token,
        )

        assert skill.config == "prod"
        assert skill.mode == DopplerMode.ENV
        assert skill.mount_path == "/custom/path"
        assert skill.mount_max_reads == 5
        assert skill.api_host == "https://custom.api.doppler.com"
        assert skill.timeout == 60
        assert skill.cache_ttl == 600

    def test_init_requires_token(self):
        """Test initialization raises error without token."""
        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(ValueError, match="Service Token is required"):
                DopplerSSHSkill(project="test-project")

    def test_init_token_from_env(self, service_token, monkeypatch):
        """Test initialization reads token from environment."""
        monkeypatch.setenv("DOPPLER_TOKEN", service_token)

        with patch("doppler_ssh.main.DopplerClient"):
            skill = DopplerSSHSkill(project="test-project")

            assert skill.service_token == service_token

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_init_sets_up_components(self, mock_client_cls, mock_security_cls, service_token):
        """Test initialization sets up all components."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        assert skill.security is not None
        assert skill.resolver is not None
        assert skill.cache is not None

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_mode_mount_sets_mounter(self, mock_client_cls, mock_security_cls, service_token):
        """Test MOUNT mode sets up mounter."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        with patch("doppler_ssh.main.DopplerMounter") as mock_mounter_cls:
            skill = DopplerSSHSkill(
                project="test-project",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            mock_mounter_cls.assert_called_once()
            assert skill.mounter is not None

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_mode_env_no_mounter(self, mock_client_cls, mock_security_cls, service_token):
        """Test ENV mode does not set up mounter."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            mode=DopplerMode.ENV,
            service_token=service_token,
        )

        assert skill.mounter is None

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_from_config(self, mock_client_cls, mock_security_cls, service_token, temp_yaml_config):
        """Test from_config class method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill.from_config(temp_yaml_config)

        assert skill is not None
        assert skill.project == "ssh-mcp-server"

    def test_load_host_config_mount_mode(self, service_token):
        """Test load_host_config in MOUNT mode."""
        with patch("doppler_ssh.main.SecurityManager") as mock_security_cls:
            with patch("doppler_ssh.main.DopplerClient"):
                with patch("doppler_ssh.main.DopplerMounter") as mock_mounter_cls:
                    mock_security_instance = MagicMock()
                    mock_security_instance.validate_token_type.return_value = "Service Token"
                    mock_security_cls.return_value = mock_security_instance

                    mock_mounter = MagicMock()
                    mock_mounter.read_all_secrets.return_value = {
                        "password": "test-password",
                        "key_passphrase": "test-passphrase",
                    }
                    mock_mounter_cls.return_value = mock_mounter

                    skill = DopplerSSHSkill(
                        project="test-project",
                        mode=DopplerMode.MOUNT,
                        service_token=service_token,
                    )

                    config = skill.load_host_config("test-host")

                    assert config.name == "test-host"
                    assert config.password == "test-password"
                    assert config.key_passphrase == "test-passphrase"
                    assert config.auth_source == "doppler"

    def test_load_host_config_env_mode(self, service_token, monkeypatch):
        """Test load_host_config in ENV mode."""
        monkeypatch.setenv("SSHMCP_HOST_TEST_HOST_PASSWORD", "env-password")

        with patch("doppler_ssh.main.SecurityManager") as mock_security_cls:
            with patch("doppler_ssh.main.DopplerClient"):
                mock_security_instance = MagicMock()
                mock_security_instance.validate_token_type.return_value = "Service Token"
                mock_security_cls.return_value = mock_security_instance

                skill = DopplerSSHSkill(
                    project="test-project",
                    mode=DopplerMode.ENV,
                    service_token=service_token,
                )

                config = skill.load_host_config("test-host")

                assert config.name == "test-host"
                assert config.auth_source == "doppler"

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_load_all_hosts(self, mock_client_cls, mock_security_cls, service_token):
        """Test load_all_hosts method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        with patch("doppler_ssh.main.DopplerMounter") as mock_mounter_cls:
            mock_mounter = MagicMock()
            mock_mounter.read_all_secrets.return_value = {"password": "test"}
            mock_mounter_cls.return_value = mock_mounter

            skill = DopplerSSHSkill(
                project="test-project",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            host_configs = {
                "host1": {"host": "192.168.1.1", "username": "admin"},
                "host2": {"host": "192.168.1.2", "username": "root"},
            }

            result = skill.load_all_hosts(host_configs)

            assert len(result) == 2
            assert "host1" in result
            assert "host2" in result

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_secure_clear(self, mock_client_cls, mock_security_cls, service_token):
        """Test secure_clear method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        from doppler_ssh.core.config import HostConfig

        host_config = HostConfig(name="test", host="127.0.0.1")
        host_config.password = "secret"

        skill.secure_clear(host_config)

        assert host_config.password is None

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_generate_mount_template(self, mock_client_cls, mock_security_cls, service_token):
        """Test generate_mount_template method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        template = skill.generate_mount_template("prod-db")

        assert "prod-db" in template or "PROD_DB" in template
        assert "PASSWORD" in template
        assert "KEY_PASSPHRASE" in template
        assert "SUDO_PASSWORD" in template
        assert "SSH_KEY" in template

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_validate_setup_valid(self, mock_client_cls, mock_security_cls, service_token):
        """Test validate_setup with valid config."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        mock_client = MagicMock()
        mock_client.list_projects.return_value = [
            {"name": "test-project"},
            {"name": "ssh-mcp-server"},
        ]
        mock_client_cls.return_value = mock_client

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        result = skill.validate_setup()

        assert "valid" in result
        assert "errors" in result
        assert "warnings" in result
        assert "info" in result

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_validate_setup_warns_personal_token(
        self, mock_client_cls, mock_security_cls, personal_token
    ):
        """Test validate_setup warns about personal token."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Personal Token"
        mock_security_cls.return_value = mock_security_instance

        mock_client = MagicMock()
        mock_client.list_projects.return_value = []
        mock_client_cls.return_value = mock_client

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=personal_token,
        )

        result = skill.validate_setup()

        assert "Personal Token" in str(result["warnings"])

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_get_cache_stats(self, mock_client_cls, mock_security_cls, service_token):
        """Test get_cache_stats method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        stats = skill.get_cache_stats()

        assert "total_entries" in stats

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_clear_cache(self, mock_client_cls, mock_security_cls, service_token):
        """Test clear_cache method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        skill.cache.set("test-key", "test-value")

        count = skill.clear_cache()

        assert count >= 0

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_close(self, mock_client_cls, mock_security_cls, service_token):
        """Test close method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        skill.close()

        mock_client.close.assert_called_once()

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_context_manager(self, mock_client_cls, mock_security_cls, service_token):
        """Test context manager."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        with DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        ) as skill:
            assert skill is not None

        mock_client.close.assert_called_once()


class TestDopplerSSHSkillInternal:
    """Tests for internal methods of DopplerSSHSkill."""

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_validate_token_logs_warning(self, mock_client_cls, mock_security_cls, personal_token):
        """Test _validate_token logs warning for personal token."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Personal Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=personal_token,
        )

        mock_security_instance.validate_token_type.assert_called()

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_init_components(self, mock_client_cls, mock_security_cls, service_token):
        """Test _init_components method."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            service_token=service_token,
        )

        assert hasattr(skill, "cache")
        assert hasattr(skill, "client")


class TestDopplerMode:
    """Tests for DopplerMode enum usage in DopplerSSHSkill."""

    @patch("doppler_ssh.main.SecurityManager")
    @patch("doppler_ssh.main.DopplerClient")
    def test_mode_string_conversion(self, mock_client_cls, mock_security_cls, service_token):
        """Test mode accepts string."""
        mock_security_instance = MagicMock()
        mock_security_instance.validate_token_type.return_value = "Service Token"
        mock_security_cls.return_value = mock_security_instance

        skill = DopplerSSHSkill(
            project="test-project",
            mode="mount",
            service_token=service_token,
        )

        assert skill.mode == DopplerMode.MOUNT


@pytest.fixture
def temp_yaml_config(tmp_path, sample_yaml_config):
    """Create a temporary YAML config file."""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(sample_yaml_config)
    return config_file
