"""SSH connection integration tests with mock SSH server."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from doppler_ssh import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode
from doppler_ssh.ssh.connection import SSHConnection, SSHConnectionError


@pytest.mark.integration
class TestSSHConnectionIntegration:
    """Integration tests for SSH connection with Doppler authentication."""

    def test_ssh_connection_initialization(self, service_token):
        """Test SSHConnection initializes correctly."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            assert conn.doppler_skill is doppler_skill
            assert conn.timeout == 30

    def test_ssh_connection_with_custom_timeout(self, service_token):
        """Test SSHConnection with custom timeout."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill, timeout=60)

            assert conn.timeout == 60

    @patch("paramiko.SSHClient")
    def test_connect_with_password_auth(
        self, mock_ssh_client, service_token, mock_host_secrets_dir
    ):
        """Test SSH connection with password authentication."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance
        mock_client_instance.connect = MagicMock()
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            client = conn.connect(
                host="192.168.1.100",
                port=22,
                username="admin",
                password="test-password",
                use_key=False,
            )

            assert client is not None
            mock_client_instance.connect.assert_called_once()
            call_kwargs = mock_client_instance.connect.call_args[1]
            assert call_kwargs["hostname"] == "192.168.1.100"
            assert call_kwargs["username"] == "admin"
            assert "password" in call_kwargs

    @patch("paramiko.SSHClient")
    def test_connect_with_key_auth(self, mock_ssh_client, service_token, mock_host_secrets_dir):
        """Test SSH connection with key authentication."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance
        mock_client_instance.connect = MagicMock()
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            client = conn.connect(
                host="192.168.1.100",
                port=22,
                username="admin",
                use_key=True,
            )

            assert client is not None
            mock_client_instance.connect.assert_called_once()

    @patch("paramiko.SSHClient")
    def test_connect_failure_raises_error(self, mock_ssh_client, service_token):
        """Test connection failure raises SSHConnectionError."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance
        mock_client_instance.connect = MagicMock(side_effect=Exception("Connection refused"))

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            with pytest.raises(SSHConnectionError, match="Failed to connect"):
                conn.connect(
                    host="192.168.1.100",
                    port=22,
                    username="admin",
                )

    def test_disconnect(self, service_token):
        """Test disconnect closes connection."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            conn.disconnect()

            assert conn._client is None
            assert not conn.is_connected

    @patch("paramiko.SSHClient")
    def test_exec_command(self, mock_ssh_client, service_token):
        """Test executing command on remote host."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance

        mock_stdin = MagicMock()
        mock_stdout = MagicMock()
        mock_stderr = MagicMock()
        mock_stdout.read.return_value = b"ls output"
        mock_stderr.read.return_value = b""
        mock_stdout.channel.recv_exit_status.return_value = 0

        mock_client_instance.exec_command.return_value = (mock_stdin, mock_stdout, mock_stderr)
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            conn._connected = True
            conn._client = mock_client_instance
            conn._host = "192.168.1.100"
            conn._port = 22
            conn._username = "admin"

            stdin, stdout, stderr = conn.exec_command("ls -la")

            mock_client_instance.exec_command.assert_called_once_with("ls -la", timeout=30)

    @patch("paramiko.SSHClient")
    def test_exec_command_not_connected_raises_error(self, mock_ssh_client, service_token):
        """Test exec_command raises error when not connected."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            with pytest.raises(SSHConnectionError, match="Not connected"):
                conn.exec_command("ls -la")

    @patch("paramiko.SSHClient")
    def test_execute_returns_dict(self, mock_ssh_client, service_token):
        """Test execute returns properly formatted dict."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance

        mock_stdin = MagicMock()
        mock_stdout = MagicMock()
        mock_stderr = MagicMock()
        mock_stdout.read.return_value = b"output"
        mock_stderr.read.return_value = b"error"
        mock_stdout.channel.recv_exit_status.return_value = 0

        mock_client_instance.exec_command.return_value = (mock_stdin, mock_stdout, mock_stderr)
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            conn._connected = True
            conn._client = mock_client_instance
            conn._host = "192.168.1.100"
            conn._port = 22
            conn._username = "admin"

            result = conn.execute("ls -la")

            assert result["stdout"] == "output"
            assert result["stderr"] == "error"
            assert result["returncode"] == 0

    @patch("paramiko.SSHClient")
    def test_check_connection(self, mock_ssh_client, service_token):
        """Test check_connection returns correct status."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance

        mock_transport = MagicMock()
        mock_transport.is_active.return_value = True
        mock_client_instance.get_transport.return_value = mock_transport

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            conn._connected = True
            conn._client = mock_client_instance

            assert conn.check_connection() is True

    @patch("paramiko.SSHClient")
    def test_check_connection_not_connected(self, mock_ssh_client, service_token):
        """Test check_connection returns False when not connected."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            assert conn.check_connection() is False

    @patch("paramiko.SSHClient")
    def test_context_manager(self, mock_ssh_client, service_token):
        """Test SSHConnection as context manager."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance
        mock_client_instance.connect = MagicMock()
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path="/tmp/test-secrets",
            )

            with SSHConnection(doppler_skill=doppler_skill) as conn:
                assert conn.doppler_skill is doppler_skill

    def test_ssh_connection_without_doppler_skill(self):
        """Test SSHConnection works without Doppler skill."""
        conn = SSHConnection()

        assert conn.doppler_skill is None


@pytest.mark.integration
class TestSSHConnectionEdgeCases:
    """Edge case tests for SSH connection."""

    @patch("paramiko.SSHClient")
    def test_connect_missing_username_raises_error(self, mock_ssh_client, service_token):
        """Test connecting without username raises error."""
        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
            )

            conn = SSHConnection(doppler_skill=doppler_skill)

            with pytest.raises(SSHConnectionError, match="Username is required"):
                conn.connect(
                    host="192.168.1.100",
                    port=22,
                )

    @patch("paramiko.SSHClient")
    def test_double_connect_returns_existing(
        self, mock_ssh_client, service_token, mock_host_secrets_dir
    ):
        """Test double connect returns existing connection."""
        mock_client_instance = MagicMock()
        mock_ssh_client.return_value = mock_client_instance
        mock_client_instance.connect = MagicMock()
        mock_client_instance.get_transport = MagicMock(
            return_value=MagicMock(is_active=MagicMock(return_value=True))
        )

        with patch(
            "doppler_ssh.core.security.SecurityManager.validate_token_type"
        ) as mock_validate:
            mock_validate.return_value = "Service Token"

            doppler_skill = DopplerSSHSkill(
                project="ssh-mcp-server",
                config="prod",
                mode=DopplerMode.MOUNT,
                service_token=service_token,
                mount_path=str(mock_host_secrets_dir.parent),
            )

            conn = SSHConnection(doppler_skill=doppler_skill)
            client1 = conn.connect(
                host="192.168.1.100",
                port=22,
                username="admin",
                use_key=False,
            )
            client2 = conn.connect(
                host="192.168.1.100",
                port=22,
                username="admin",
                use_key=False,
            )

            assert client1 is client2
