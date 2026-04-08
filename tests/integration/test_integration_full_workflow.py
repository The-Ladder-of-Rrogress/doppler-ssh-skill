"""Full workflow integration tests: config → secrets → SSH connection."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from doppler_ssh import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode, HostConfig
from doppler_ssh.ssh.connection import SSHConnection, SSHConnectionError


@pytest.mark.integration
class TestFullWorkflowIntegration:
    """Full workflow integration tests."""

    def test_full_workflow_config_to_ssh_connection(self, service_token, mock_host_secrets_dir):
        """Test complete workflow from config loading to SSH connection."""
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

            with patch("paramiko.SSHClient") as mock_ssh_client:
                mock_client_instance = MagicMock()
                mock_ssh_client.return_value = mock_client_instance
                mock_client_instance.connect = MagicMock()
                mock_client_instance.get_transport = MagicMock(
                    return_value=MagicMock(is_active=MagicMock(return_value=True))
                )

                conn = SSHConnection(doppler_skill=skill)
                client = conn.connect(
                    host="192.168.1.100",
                    port=22,
                    username="admin",
                    use_key=False,
                )

                assert client is not None
                conn.disconnect()

            skill.secure_clear(host_config)
            assert host_config.password is None

    def test_full_workflow_with_multiple_hosts(
        self, service_token, mock_host_secrets_dir, mock_staging_secrets_dir
    ):
        """Test workflow with multiple hosts configuration."""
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

            host_configs = skill.load_all_hosts(
                {
                    "prod-db": {"host": "192.168.1.100", "port": 22, "username": "admin"},
                    "staging": {"host": "192.168.1.101", "port": 22, "username": "deploy"},
                }
            )

            assert len(host_configs) == 2

            for name, config in host_configs.items():
                if name == "prod-db":
                    assert config.host == "192.168.1.100"
                elif name == "staging":
                    assert config.host == "192.168.1.101"

    def test_workflow_with_key_authentication(self, service_token, mock_host_secrets_dir):
        """Test workflow with SSH key authentication."""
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
            assert host_config.ssh_key is not None
            assert "PRIVATE KEY" in host_config.ssh_key

            with patch("paramiko.SSHClient") as mock_ssh_client:
                mock_client_instance = MagicMock()
                mock_ssh_client.return_value = mock_client_instance
                mock_client_instance.connect = MagicMock()
                mock_client_instance.get_transport = MagicMock(
                    return_value=MagicMock(is_active=MagicMock(return_value=True))
                )

                conn = SSHConnection(doppler_skill=skill)
                client = conn.connect(
                    host="192.168.1.100",
                    port=22,
                    username="admin",
                    use_key=True,
                )

                assert client is not None

    def test_workflow_with_sudo_password(self, service_token, mock_host_secrets_dir):
        """Test workflow with sudo password for privileged commands."""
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
            assert host_config.sudo_password == "test-sudo-password"

            with patch("paramiko.SSHClient") as mock_ssh_client:
                mock_client_instance = MagicMock()
                mock_ssh_client.return_value = mock_client_instance

                mock_stdin = MagicMock()
                mock_stdout = MagicMock()
                mock_stderr = MagicMock()
                mock_stdout.read.return_value = b"done"
                mock_stderr.read.return_value = b""
                mock_stdout.channel.recv_exit_status.return_value = 0

                mock_client_instance.exec_command.return_value = (
                    mock_stdin,
                    mock_stdout,
                    mock_stderr,
                )
                mock_client_instance.get_transport = MagicMock(
                    return_value=MagicMock(is_active=MagicMock(return_value=True))
                )

                conn = SSHConnection(doppler_skill=skill)
                conn._connected = True
                conn._client = mock_client_instance
                conn._sudo_password = "test-sudo-password"
                conn._host = "192.168.1.100"
                conn._port = 22
                conn._username = "admin"

                result = conn.execute("rm -rf /tmp/test", sudo=True)

                assert result["returncode"] == 0

    def test_workflow_with_config_file(self, temp_yaml_file, service_token, mock_host_secrets_dir):
        """Test workflow starting from config file."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            skill = DopplerSSHSkill.from_config(
                temp_yaml_file,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            assert skill.project == "ssh-mcp-server"
            assert skill.config == "prod"

            host_config = skill.load_host_config("prod-db")
            assert host_config.password == "test-password-123"

    def test_workflow_env_mode(self, service_token, env_vars, sample_secrets):
        """Test workflow in environment variable mode."""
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
            assert host_config.password == "secret-password-123"
            assert host_config.key_passphrase == "secret-passphrase"

            with patch("paramiko.SSHClient") as mock_ssh_client:
                mock_client_instance = MagicMock()
                mock_ssh_client.return_value = mock_client_instance
                mock_client_instance.connect = MagicMock()
                mock_client_instance.get_transport = MagicMock(
                    return_value=MagicMock(is_active=MagicMock(return_value=True))
                )

                conn = SSHConnection(doppler_skill=skill)
                client = conn.connect(
                    host="prod-db",
                    host_config={
                        "host": "192.168.1.100",
                        "port": 22,
                        "username": "admin",
                    },
                    use_key=False,
                )

                assert client is not None

    def test_workflow_with_validation(self, service_token):
        """Test workflow includes setup validation."""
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
            ]
            skill.client.list_projects = MagicMock(return_value=mock_projects)

            result = skill.validate_setup()

            assert result["valid"] is True
            assert "projects_count" in result["info"]

    def test_workflow_error_handling_missing_token(self):
        """Test error handling when token is missing."""
        with pytest.raises(ValueError, match="Doppler Service Token is required"):
            DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
            )

    def test_workflow_error_handling_invalid_host(self, service_token, mock_mount_path):
        """Test error handling for invalid host."""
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

            host_config = skill.load_host_config("nonexistent")

            assert host_config.password is None

    def test_workflow_context_manager(self, service_token, mock_host_secrets_dir):
        """Test full workflow using context manager."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            with DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            ) as skill:
                host_config = skill.load_host_config("prod-db")
                assert host_config.password == "test-password-123"

                with patch("paramiko.SSHClient") as mock_ssh_client:
                    mock_client_instance = MagicMock()
                    mock_ssh_client.return_value = mock_client_instance
                    mock_client_instance.connect = MagicMock()
                    mock_client_instance.get_transport = MagicMock(
                        return_value=MagicMock(is_active=MagicMock(return_value=True))
                    )

                    with SSHConnection(doppler_skill=skill) as conn:
                        client = conn.connect(
                            host="prod-db",
                            host_config={
                                "host": "192.168.1.100",
                                "port": 22,
                                "username": "admin",
                            },
                        )
                        assert client is not None


@pytest.mark.integration
class TestFullWorkflowEdgeCases:
    """Edge case tests for full workflow."""

    def test_workflow_partial_secrets(self, service_token, mock_mount_path):
        """Test workflow with partial secrets."""
        host_dir = mock_mount_path / "PARTIAL"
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

            host_config = skill.load_host_config("partial")
            assert host_config.password == "only-password"
            assert host_config.key_passphrase is None

    def test_workflow_with_cache(self, service_token, env_vars, sample_secrets):
        """Test workflow with secret caching."""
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
                cache_ttl=60,
            )

            host_config1 = skill.load_host_config("prod-db")
            host_config2 = skill.load_host_config("prod-db")

            assert host_config1.password == host_config2.password

    def test_workflow_clear_and_reload(self, service_token, env_vars, sample_secrets):
        """Test clearing and reloading secrets."""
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
            assert host_config.password is not None

            skill.secure_clear(host_config)
            assert host_config.password is None

            host_config_new = skill.load_host_config("prod-db")
            assert host_config_new.password is not None
