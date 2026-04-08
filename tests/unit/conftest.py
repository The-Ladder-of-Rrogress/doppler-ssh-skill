"""Pytest fixtures for Doppler SSH Skill tests."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def mock_logger():
    """Create a mock logger."""
    logger = MagicMock(spec=logging.Logger)
    logger.debug = MagicMock()
    logger.info = MagicMock()
    logger.warning = MagicMock()
    logger.error = MagicMock()
    return logger


@pytest.fixture
def service_token():
    """Valid Doppler Service Token."""
    return "dp.st.a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"


@pytest.fixture
def personal_token():
    """Doppler Personal Token (for testing warnings)."""
    return "dp.pt.a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"


@pytest.fixture
def cli_token():
    """Doppler CLI Token."""
    return "dp.ct.a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"


@pytest.fixture
def sample_secrets() -> Dict[str, str]:
    """Sample secrets dictionary."""
    return {
        "SSHMCP_HOST_PROD_DB_PASSWORD": "secret-password-123",
        "SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE": "secret-passphrase",
        "SSHMCP_HOST_PROD_DB_SUDO_PASSWORD": "secret-sudo-password",
        "SSHMCP_HOST_PROD_DB_SSH_KEY": "-----BEGIN RSA PRIVATE KEY-----\ntest-key\n-----END RSA PRIVATE KEY-----",
    }


@pytest.fixture
def sample_host_config() -> Dict[str, Any]:
    """Sample host configuration."""
    return {
        "name": "prod-db",
        "host": "192.168.1.100",
        "port": 22,
        "username": "admin",
        "auth_type": "password",
        "auth_source": "doppler",
    }


@pytest.fixture
def sample_yaml_config() -> str:
    """Sample YAML configuration content."""
    return """
doppler:
  enabled: true
  mode: mount
  project: ssh-mcp-server
  config: prod
  mount_path: /run/secrets/ssh
  mount_max_reads: 1
  api_host: https://api.doppler.com
  timeout: 30
  cache_ttl: 300
"""


@pytest.fixture
def temp_yaml_file(tmp_path, sample_yaml_config):
    """Create a temporary YAML config file."""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(sample_yaml_config)
    return config_file


@pytest.fixture
def mock_httpx_response():
    """Create a mock httpx response."""

    def create_response(status_code: int = 200, json_data: Optional[Dict] = None, text: str = ""):
        response = MagicMock()
        response.status_code = status_code
        response.json.return_value = json_data or {}
        response.text = text
        response.url = "https://api.doppler.com/test"
        return response

    return create_response


@pytest.fixture
def mock_doppler_api(mock_httpx_response):
    """Mock Doppler API responses."""

    def create_mock(
        secrets: Optional[Dict[str, str]] = None,
        projects: Optional[list] = None,
        configs: Optional[list] = None,
    ):
        mock = MagicMock()

        secrets_data = {}
        if secrets:
            for name, value in secrets.items():
                secrets_data[name] = {"raw": value}

        mock.get_secrets.return_value = secrets or {}

        mock.list_projects.return_value = projects or [
            {"name": "ssh-mcp-server", "slug": "ssh-mcp-server"},
            {"name": "other-project", "slug": "other-project"},
        ]

        mock.list_configs.return_value = configs or [
            {"name": "dev", "slug": "dev"},
            {"name": "prod", "slug": "prod"},
        ]

        return mock

    return create_mock


@pytest.fixture
def mock_httpx_client(mock_httpx_response):
    """Create a mock httpx.Client."""
    with patch("httpx.Client") as mock_client:
        instance = MagicMock()

        def mock_get(url, **kwargs):
            return mock_httpx_response()

        instance.get = mock_get
        instance.close = MagicMock()

        mock_client.return_value = instance
        yield mock_client


@pytest.fixture
def mock_doppler_client(mocker):
    """Create a mock DopplerClient."""
    mock = MagicMock()
    mock.get_secrets.return_value = {
        "SSHMCP_HOST_PROD_DB_PASSWORD": "test-password",
        "SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE": "test-passphrase",
    }
    mock.list_projects.return_value = [{"name": "test-project"}]
    mock.list_configs.return_value = [{"name": "dev"}]
    mock.close = MagicMock()
    return mock


@pytest.fixture
def mock_security_manager(mock_logger):
    """Create a mock SecurityManager."""
    from doppler_ssh.core.security import SecurityManager

    with patch.object(SecurityManager, "__init__", lambda self, logger=None: None):
        manager = SecurityManager()
        manager.logger = mock_logger
        return manager


@pytest.fixture
def env_vars(monkeypatch):
    """Set environment variables for tests."""

    def set_vars(**kwargs):
        for key, value in kwargs.items():
            monkeypatch.setenv(key, value)

    return set_vars


@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    """Reset environment variables after each test."""
    yield
    # Clean up DOPPLER_TOKEN if set by test
    monkeypatch.delenv("DOPPLER_TOKEN", raising=False)


@pytest.fixture
def mock_mount_path(tmp_path):
    """Create a temporary mount path."""
    mount_path = tmp_path / "secrets" / "ssh"
    mount_path.mkdir(parents=True)
    return mount_path


@pytest.fixture
def mock_host_secrets_dir(mock_mount_path):
    """Create a mock host secrets directory."""
    host_dir = mock_mount_path / "PROD_DB"
    host_dir.mkdir()

    secrets = {
        "PASSWORD": "test-password",
        "KEY_PASSPHRASE": "test-passphrase",
        "SUDO_PASSWORD": "test-sudo",
    }

    for name, value in secrets.items():
        (host_dir / name).write_text(value)

    return host_dir


@pytest.fixture
def sample_config_dict() -> Dict[str, Any]:
    """Sample configuration dictionary."""
    return {
        "enabled": True,
        "mode": "mount",
        "project": "ssh-mcp-server",
        "config": "prod",
        "mount_path": "/run/secrets/ssh",
        "mount_max_reads": 1,
        "service_token": "dp.st.test-token",
        "api_host": "https://api.doppler.com",
        "timeout": 30,
        "cache_ttl": 300,
    }


@pytest.fixture
def mock_subprocess_run(mocker):
    """Mock subprocess.run."""
    return mocker.patch("subprocess.run")
