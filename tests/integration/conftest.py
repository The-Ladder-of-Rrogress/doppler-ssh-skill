"""Integration test fixtures for Doppler SSH Skill."""

from __future__ import annotations

import json
import logging
import os
import socket
import sys
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, Optional
from unittest.mock import MagicMock, patch

import pytest
from pytest import TempPathFactory

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from doppler_ssh.core.config import DopplerConfig, DopplerMode, HostConfig


@pytest.fixture
def service_token():
    """Valid Doppler Service Token."""
    return "dp.st.test1234567890abcdefghij"


@pytest.fixture
def mock_doppler_api_server():
    """Create a mock Doppler API server."""

    class MockDopplerHandler(BaseHTTPRequestHandler):
        secrets = {}

        def log_message(self, format, *args):
            pass

        def do_GET(self):
            if self.path.startswith("/v3/configs/config/secrets"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                response = {"secrets": self.secrets}
                self.wfile.write(json.dumps(response).encode())
            elif self.path.startswith("/v3/projects"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                response = {
                    "projects": [
                        {"name": "ssh-mcp-server", "slug": "ssh-mcp-server"},
                        {"name": "test-project", "slug": "test-project"},
                    ]
                }
                self.wfile.write(json.dumps(response).encode())
            elif self.path.startswith("/v3/configs"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                response = {
                    "configs": [
                        {"name": "dev", "slug": "dev"},
                        {"name": "prod", "slug": "prod"},
                    ]
                }
                self.wfile.write(json.dumps(response).encode())
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"success": true}')

    return MockDopplerHandler


@pytest.fixture
def mock_ssh_server():
    """Create a mock SSH server for testing."""

    class MockSSHServer:
        def __init__(self, host="127.0.0.1", port=0):
            self.host = host
            self.port = port
            self._socket = None
            self._thread = None
            self._running = False
            self.authenticated = False
            self.commands_executed = []

        def start(self):
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._socket.bind((self.host, self.port))
            self._socket.listen(1)
            self.port = self._socket.getsockname()[1]
            self._running = True

            def accept_loop():
                while self._running:
                    try:
                        self._socket.settimeout(1.0)
                        conn, addr = self._socket.accept()
                        self._handle_connection(conn)
                    except socket.timeout:
                        continue
                    except Exception:
                        pass

            self._thread = threading.Thread(target=accept_loop, daemon=True)
            self._thread.start()

        def _handle_connection(self, conn):
            try:
                data = conn.recv(1024)
                if data:
                    conn.send(b"SSH-2.0-Mock_Server\r\n")
                    self.authenticated = True
                conn.close()
            except Exception:
                pass

        def stop(self):
            self._running = False
            if self._socket:
                try:
                    self._socket.close()
                except Exception:
                    pass

    return MockSSHServer


@pytest.fixture
def temp_config_dir(tmp_path_factory: TempPathFactory) -> Path:
    """Create a temporary config directory."""
    config_dir = tmp_path_factory.mktemp("config")
    return config_dir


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

hosts:
  prod-db:
    host: "192.168.1.100"
    port: 22
    username: "admin"
    auth_type: "password"
    auth_source: "doppler"
    secret_prefix: "prod"
  staging:
    host: "192.168.1.101"
    port: 22
    username: "deploy"
    auth_type: "private_key"
    auth_source: "doppler"
    secret_prefix: "staging"
"""


@pytest.fixture
def temp_yaml_file(tmp_path, sample_yaml_config):
    """Create a temporary YAML config file."""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(sample_yaml_config)
    return config_file


@pytest.fixture
def mock_mount_path(tmp_path):
    """Create a temporary mount path with secrets."""
    mount_path = tmp_path / "secrets" / "ssh"
    mount_path.mkdir(parents=True)
    return mount_path


@pytest.fixture
def mock_host_secrets_dir(mock_mount_path):
    """Create mock host secrets directory structure."""
    host_dir = mock_mount_path / "PROD_DB"
    host_dir.mkdir()

    secrets = {
        "PASSWORD": "test-password-123",
        "KEY_PASSPHRASE": "test-passphrase",
        "SUDO_PASSWORD": "test-sudo-password",
        "SSH_KEY": "-----BEGIN RSA PRIVATE KEY-----\ntest-key-data\n-----END RSA PRIVATE KEY-----",
    }

    for name, value in secrets.items():
        (host_dir / name).write_text(value)

    return host_dir


@pytest.fixture
def mock_staging_secrets_dir(mock_mount_path):
    """Create staging host secrets directory."""
    host_dir = mock_mount_path / "STAGING"
    host_dir.mkdir()

    secrets = {
        "PASSWORD": "staging-password-456",
        "KEY_PASSPHRASE": "staging-passphrase",
    }

    for name, value in secrets.items():
        (host_dir / name).write_text(value)

    return host_dir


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
def sample_host_configs() -> Dict[str, Dict[str, Any]]:
    """Sample host configurations."""
    return {
        "prod-db": {
            "host": "192.168.1.100",
            "port": 22,
            "username": "admin",
            "auth_type": "password",
            "auth_source": "doppler",
            "secret_prefix": "prod",
        },
        "staging": {
            "host": "192.168.1.101",
            "port": 22,
            "username": "deploy",
            "auth_type": "private_key",
            "auth_source": "doppler",
            "secret_prefix": "staging",
        },
    }


@pytest.fixture
def mock_httpx_response():
    """Create a mock httpx response."""

    def create_response(status_code: int = 200, json_data: Optional[Dict] = None, text: str = ""):
        response = MagicMock()
        response.status_code = status_code
        response.json.return_value = json_data or {}
        response.text = text
        response.url = "https://api.doppler.com/test"
        response.headers = {}
        return response

    return create_response


@pytest.fixture
def mock_paramiko_ssh_client():
    """Create a mock paramiko SSHClient."""
    mock = MagicMock()

    mock_ssh = MagicMock()
    mock_ssh.connect = MagicMock()
    mock_ssh.close = MagicMock()
    mock_ssh.exec_command = MagicMock(return_value=(MagicMock(), MagicMock(), MagicMock()))
    mock_ssh.get_transport = MagicMock(
        return_value=MagicMock(is_active=MagicMock(return_value=True))
    )
    mock_ssh.open_sftp = MagicMock()
    mock_ssh.get_transport.return_value.open_channel = MagicMock()

    mock.return_value = mock_ssh
    return mock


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
    monkeypatch.delenv("DOPPLER_TOKEN", raising=False)


@pytest.fixture
def mock_doppler_response():
    """Create mock Doppler API responses."""

    def create_secret_response(secrets: Dict[str, str]):
        return {"secrets": {name: {"raw": value} for name, value in secrets.items()}}

    return create_secret_response


@pytest.fixture
def mock_logger():
    """Create a mock logger."""
    logger = MagicMock(spec=logging.Logger)
    logger.debug = MagicMock()
    logger.info = MagicMock()
    logger.warning = MagicMock()
    logger.error = MagicMock()
    return logger
