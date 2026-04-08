"""Tests for doppler/mounter.py - DopplerMounter."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from doppler_ssh.doppler.mounter import DopplerMounter


class TestDopplerMounter:
    """Tests for DopplerMounter class."""

    def test_default_values(self):
        """Test default initialization values."""
        mounter = DopplerMounter()

        assert mounter.mount_path == Path("/run/secrets/ssh")
        assert mounter.max_reads == 1
        assert mounter.template_path is None
        assert mounter._mounted is False

    def test_custom_values(self):
        """Test custom initialization values."""
        template_path = Path("/tmp/template.txt")

        mounter = DopplerMounter(
            mount_path="/custom/path",
            max_reads=5,
            template_path=template_path,
        )

        assert mounter.mount_path == Path("/custom/path")
        assert mounter.max_reads == 5
        assert mounter.template_path == template_path

    def test_setup_mount(self, tmp_path):
        """Test setup_mount creates directory."""
        mounter = DopplerMounter(mount_path=tmp_path / "secrets")

        result = mounter.setup_mount()

        assert result.exists()
        assert result.is_dir()

    def test_setup_mount_parents(self, tmp_path):
        """Test setup_mount creates parent directories."""
        mounter = DopplerMounter(mount_path=tmp_path / "deep" / "path" / "secrets")

        result = mounter.setup_mount()

        assert result.exists()
        assert result.is_dir()

    def test_build_command_basic(self):
        """Test build_command basic functionality."""
        mounter = DopplerMounter(mount_path="/run/secrets/ssh", max_reads=1)

        cmd = mounter.build_command(
            project="test-project",
            config="dev",
            command=["ls"],
        )

        assert cmd[0] == "doppler"
        assert cmd[1] == "run"
        assert "--project" in cmd
        assert "test-project" in cmd
        assert "--mount" in cmd
        assert "--mount-max-reads" in cmd

    def test_build_command_with_token(self, monkeypatch):
        """Test build_command with token sets env variable."""
        monkeypatch.delenv("DOPPLER_TOKEN", raising=False)
        mounter = DopplerMounter()

        cmd = mounter.build_command(
            project="test-project",
            config="dev",
            command=["ls"],
            doppler_token="dp.st.test-token",
        )

        assert os.environ.get("DOPPLER_TOKEN") == "dp.st.test-token"

    def test_build_command_with_template(self, tmp_path):
        """Test build_command with template path."""
        template_path = tmp_path / "template.txt"

        mounter = DopplerMounter(template_path=template_path)

        cmd = mounter.build_command(
            project="test-project",
            config="dev",
            command=["ls"],
        )

        assert "--mount-template" in cmd
        assert str(template_path) in cmd

    def test_build_command_command_separator(self):
        """Test build_command includes command separator."""
        mounter = DopplerMounter()

        cmd = mounter.build_command(
            project="test-project",
            config="dev",
            command=["ls", "-la"],
        )

        assert "--" in cmd
        assert "ls" in cmd
        assert "-la" in cmd

    def test_run(self, mock_subprocess_run):
        """Test run method."""
        mounter = DopplerMounter(mount_path="/tmp/test-secrets", max_reads=1)
        mounter.mount_path.mkdir(parents=True, exist_ok=True)

        mock_subprocess_run.return_value = MagicMock(returncode=0)

        result = mounter.run(
            project="test-project",
            config="dev",
            command=["echo", "test"],
        )

        mock_subprocess_run.assert_called_once()

    def test_run_with_token(self, mock_subprocess_run):
        """Test run method with token."""
        mounter = DopplerMounter(mount_path="/tmp/test-secrets", max_reads=1)
        mounter.mount_path.mkdir(parents=True, exist_ok=True)

        mock_subprocess_run.return_value = MagicMock(returncode=0)

        result = mounter.run(
            project="test-project",
            config="dev",
            command=["echo", "test"],
            doppler_token="dp.st.test-token",
        )

        mock_subprocess_run.assert_called_once()

    def test_generate_template(self, tmp_path):
        """Test generate_template method."""
        mounter = DopplerMounter()

        secrets = {
            "PASSWORD": "SSHMCP_HOST_TEST_PASSWORD",
            "KEY": "SSHMCP_HOST_TEST_KEY",
        }

        output_path = mounter.generate_template(secrets, tmp_path / "output.tmpl")

        assert output_path.exists()
        content = output_path.read_text()
        assert "PASSWORD={{.SSHMCP_HOST_TEST_PASSWORD}}" in content

    def test_generate_template_default_path(self, tmp_path):
        """Test generate_template with default output path."""
        mounter = DopplerMounter()

        secrets = {"PASSWORD": "SECRET_NAME"}

        output_path = mounter.generate_template(secrets)

        assert output_path.exists()
        assert output_path.suffix == ".tmpl"

    def test_generate_ssh_key_template(self, tmp_path):
        """Test generate_ssh_key_template method."""
        mounter = DopplerMounter()

        output_path = mounter.generate_ssh_key_template("prod-db", tmp_path / "ssh.tmpl")

        assert output_path.exists()
        content = output_path.read_text()

        assert "PASSWORD=" in content
        assert "KEY_PASSPHRASE=" in content
        assert "SUDO_PASSWORD=" in content
        assert "SSH_KEY=" in content
        assert "PROD_DB" in content

    def test_generate_ssh_key_template_normalizes_name(self, tmp_path):
        """Test generate_ssh_key_template normalizes host name."""
        mounter = DopplerMounter()

        output_path = mounter.generate_ssh_key_template("prod-db-01", tmp_path / "ssh.tmpl")

        content = output_path.read_text()

        assert "PROD_DB_01" in content

    def test_read_secret_exists(self, mock_host_secrets_dir):
        """Test read_secret returns value when exists."""
        mounter = DopplerMounter(mount_path=mock_host_secrets_dir.parent)

        result = mounter.read_secret("prod-db", "password")

        assert result == "test-password"

    def test_read_secret_not_exists(self, mock_mount_path):
        """Test read_secret returns None when not exists."""
        mounter = DopplerMounter(mount_path=mock_mount_path)

        result = mounter.read_secret("nonexistent", "password")

        assert result is None

    def test_read_secret_normalizes_name(self, mock_host_secrets_dir):
        """Test read_secret normalizes host name."""
        mounter = DopplerMounter(mount_path=mock_host_secrets_dir.parent)

        result = mounter.read_secret("prod-db", "PASSWORD")

        assert result == "test-password"

    def test_read_all_secrets(self, mock_host_secrets_dir):
        """Test read_all_secrets returns all secrets."""
        mounter = DopplerMounter(mount_path=mock_host_secrets_dir.parent)

        result = mounter.read_all_secrets("prod-db")

        assert "password" in result
        assert "key_passphrase" in result
        assert "sudo_password" in result

    def test_read_all_secrets_nonexistent_host(self, mock_mount_path):
        """Test read_all_secrets returns empty dict for nonexistent host."""
        mounter = DopplerMounter(mount_path=mock_mount_path)

        result = mounter.read_all_secrets("nonexistent")

        assert result == {}

    def test_read_all_secrets_normalizes_name(self, mock_host_secrets_dir):
        """Test read_all_secrets normalizes host name."""
        mounter = DopplerMounter(mount_path=mock_host_secrets_dir.parent)

        result = mounter.read_all_secrets("PROD-DB")

        assert len(result) > 0

    def test_cleanup(self):
        """Test cleanup method."""
        mounter = DopplerMounter()
        mounter._mounted = True

        mounter.cleanup()

        assert mounter._mounted is False

    def test_context_manager(self, tmp_path):
        """Test context manager."""
        mounter = DopplerMounter(mount_path=tmp_path / "secrets")

        with mounter as m:
            assert m.mount_path.exists()

    def test_build_command_with_complex_command(self):
        """Test build_command with complex command."""
        mounter = DopplerMounter()

        cmd = mounter.build_command(
            project="test-project",
            config="dev",
            command=["python", "-c", "print('hello')"],
        )

        assert "python" in cmd
        assert "-c" in cmd
        assert "print('hello')" in cmd


class TestDopplerMounterPaths:
    """Tests for path handling in DopplerMounter."""

    def test_mount_path_as_string(self):
        """Test mount_path accepts string."""
        mounter = DopplerMounter(mount_path="/tmp/test")

        assert isinstance(mounter.mount_path, Path)

    def test_mount_path_as_pathlib(self):
        """Test mount_path accepts Path object."""
        mounter = DopplerMounter(mount_path=Path("/tmp/test"))

        assert isinstance(mounter.mount_path, Path)

    def test_mount_path_str_conversion(self, tmp_path):
        """Test mount_path converts to string correctly."""
        mounter = DopplerMounter(mount_path=tmp_path / "secrets")

        cmd = mounter.build_command(
            project="test",
            config="dev",
            command=["ls"],
        )

        mount_idx = cmd.index("--mount")
        assert str(tmp_path / "secrets") in cmd[mount_idx + 1]


class TestDopplerMounterIntegration:
    """Integration tests for DopplerMounter."""

    def test_full_workflow(self, tmp_path, mock_subprocess_run):
        """Test full workflow: setup, build command, run."""
        mounter = DopplerMounter(
            mount_path=tmp_path / "secrets",
            max_reads=2,
        )

        mounter.setup_mount()

        cmd = mounter.build_command(
            project="ssh-mcp-server",
            config="prod",
            command=["ssh", "user@host"],
        )

        assert "--project" in cmd
        assert "ssh-mcp-server" in cmd

        mock_subprocess_run.return_value = MagicMock(returncode=0)
        result = mounter.run(
            project="ssh-mcp-server",
            config="prod",
            command=["ssh", "user@host"],
        )

        assert result.returncode == 0

    def test_read_multiple_hosts(self, tmp_path):
        """Test reading secrets from multiple hosts."""
        mounter = DopplerMounter(mount_path=tmp_path / "secrets")

        host1_dir = tmp_path / "secrets" / "HOST1"
        host1_dir.mkdir(parents=True)
        (host1_dir / "PASSWORD").write_text("pass1")

        host2_dir = tmp_path / "secrets" / "HOST2"
        host2_dir.mkdir(parents=True)
        (host2_dir / "PASSWORD").write_text("pass2")

        secrets1 = mounter.read_all_secrets("host1")
        secrets2 = mounter.read_all_secrets("host2")

        assert secrets1["password"] == "pass1"
        assert secrets2["password"] == "pass2"
