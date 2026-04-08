"""SSH connection wrapper module."""

from __future__ import annotations

import logging
import shlex
import socket
import threading
from typing import Any, Dict, Optional

try:
    import paramiko
except ImportError:
    paramiko = None

from doppler_ssh.core.security import SecurityManager
from doppler_ssh.doppler.client import DopplerClient
from doppler_ssh.ssh.key_manager import SSHKeyManager


class SSHConnectionError(Exception):
    """SSH connection related errors."""

    pass


class SSHConnection:
    """
    SSH connection wrapper with integrated Doppler authentication.

    Provides secure SSH connections with automatic key/password management.

    Example:
        >>> conn = SSHConnection(doppler_skill)
        >>> client = conn.connect("prod-db", "192.168.1.100")
        >>> stdin, stdout, stderr = client.exec_command("ls -la")
        >>> conn.disconnect()
    """

    def __init__(
        self,
        doppler_skill: Optional["DopplerSSHSkill"] = None,
        key_manager: Optional[SSHKeyManager] = None,
        logger: Optional[logging.Logger] = None,
        timeout: int = 30,
    ):
        """
        Initialize SSH connection wrapper.

        Args:
            doppler_skill: DopplerSSHSkill instance
            key_manager: Optional SSHKeyManager instance
            logger: Optional logger
            timeout: Connection timeout in seconds
        """
        if paramiko is None:
            raise SSHConnectionError("paramiko is required. Install with: pip install paramiko")

        self.doppler_skill = doppler_skill
        self.key_manager = key_manager or SSHKeyManager(doppler_skill)
        self.logger = logger or logging.getLogger(__name__)
        self.security = SecurityManager(self.logger)
        self.timeout = timeout

        self._client: Optional[paramiko.SSHClient] = None
        self._transport: Optional[paramiko.Transport] = None
        self._connected = False
        self._lock = threading.Lock()

    def connect(
        self,
        host: str,
        port: int = 22,
        username: Optional[str] = None,
        password: Optional[str] = None,
        key_type: str = "ed25519",
        use_key: bool = True,
        sudo_password: Optional[str] = None,
    ) -> paramiko.SSHClient:
        """
        Connect to SSH server.

        Args:
            host: Hostname or IP
            port: SSH port
            username: SSH username
            password: SSH password (if not using key)
            key_type: Key type for authentication
            use_key: Whether to use key authentication
            sudo_password: Optional sudo password

        Returns:
            Connected paramiko SSHClient
        """
        with self._lock:
            if self._connected:
                self.logger.warning("Already connected")
                return self._client

            # Load credentials from Doppler if available
            if self.doppler_skill:
                host_config = self.doppler_skill.load_host_config(host)

                if not username:
                    username = host_config.username
                if use_key and not password:
                    key = self.key_manager.load_key(host, key_type)
                    if not key and host_config.ssh_key:
                        key = host_config.ssh_key
                        self.key_manager.save_key(host, key, key_type)
                if not password:
                    password = host_config.password
                if not sudo_password:
                    sudo_password = host_config.sudo_password

            if not username:
                raise SSHConnectionError("Username is required")

            # Create SSH client
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_kwargs: Dict[str, Any] = {
                "hostname": host,
                "port": port,
                "username": username,
                "timeout": self.timeout,
            }

            if use_key and (key := self.key_manager.load_key(host, key_type)):
                key_obj = paramiko.RSAKey.from_private_key(paramiko.StringIO(key))
                connect_kwargs["pkey"] = key_obj
            elif password:
                connect_kwargs["password"] = password

            try:
                self.logger.info(f"Connecting to {host}:{port}")
                self._client.connect(**connect_kwargs)
                self._connected = True

                # Store host info for later use
                self._host = host
                self._port = port
                self._username = username
                self._sudo_password = sudo_password

                self.security.log_access(host, "ssh_connection")
                self.logger.info(f"Connected to {host}")

            except Exception as e:
                raise SSHConnectionError(f"Failed to connect to {host}: {e}") from e

            return self._client

    def disconnect(self) -> None:
        """
        Disconnect from SSH server.
        """
        with self._lock:
            if self._client:
                try:
                    self._client.close()
                except Exception as e:
                    self.logger.warning(f"Error closing connection: {e}")

            if self._transport:
                try:
                    self._transport.close()
                except Exception as e:
                    self.logger.warning(f"Error closing transport: {e}")

            self._client = None
            self._transport = None
            self._connected = False

            self.logger.info("Disconnected")

    def exec_command(
        self, command: str, timeout: Optional[int] = None, sudo: bool = False
    ) -> tuple[Any, Any, Any]:
        """
        Execute command on remote server.

        Args:
            command: Command to execute
            timeout: Command timeout
            sudo: Whether to run with sudo

        Returns:
            Tuple of (stdin, stdout, stderr)
        """
        if not self._connected or not self._client:
            raise SSHConnectionError("Not connected")

        if sudo and self._sudo_password:
            command = f"echo {shlex.quote(self._sudo_password)} | sudo -S {shlex.quote(command)}"

        timeout = timeout or self.timeout

        try:
            self.logger.debug(f"Executing: {command}")
            stdin, stdout, stderr = self._client.exec_command(command, timeout=timeout)

            return stdin, stdout, stderr
        except Exception as e:
            raise SSHConnectionError(f"Failed to execute command: {e}") from e

    def execute(
        self, command: str, timeout: Optional[int] = None, sudo: bool = False
    ) -> Dict[str, Any]:
        """
        Execute command and return result.

        Args:
            command: Command to execute
            timeout: Command timeout
            sudo: Whether to run with sudo

        Returns:
            Dict with stdout, stderr, returncode
        """
        stdin, stdout, stderr = self.exec_command(command, timeout, sudo)

        return {
            "stdout": stdout.read().decode("utf-8"),
            "stderr": stderr.read().decode("utf-8"),
            "returncode": stdout.channel.recv_exit_status(),
        }

    def open_sftp(self) -> Any:
        """
        Open SFTP session.

        Returns:
            SFTP session
        """
        if not self._connected or not self._client:
            raise SSHConnectionError("Not connected")

        try:
            return self._client.open_sftp()
        except Exception as e:
            raise SSHConnectionError(f"Failed to open SFTP: {e}") from e

    def check_connection(self) -> bool:
        """
        Check if connection is alive.

        Returns:
            True if connected
        """
        if not self._connected or not self._client:
            return False

        try:
            transport = self._client.get_transport()
            return transport is not None and transport.is_active()
        except Exception:
            return False

    def get_transport(self) -> Optional[paramiko.Transport]:
        """
        Get transport layer.

        Returns:
            Transport or None
        """
        if self._client:
            return self._client.get_transport()
        return None

    def forward_local(self, local_port: int, remote_host: str, remote_port: int) -> Any:
        """
        Forward local port to remote.

        Args:
            local_port: Local port to bind
            remote_host: Remote host
            remote_port: Remote port

        Returns:
            Listener thread
        """
        if not self._connected:
            raise SSHConnectionError("Not connected")

        transport = self.get_transport()
        if not transport:
            raise SSHConnectionError("No transport available")

        try:
            return transport.open_channel(
                "direct-tcpip", (remote_host, remote_port), ("127.0.0.1", local_port)
            )
        except Exception as e:
            raise SSHConnectionError(f"Failed to open port forward: {e}") from e

    @property
    def is_connected(self) -> bool:
        """Check if connected."""
        return self._connected

    def __enter__(self) -> "SSHConnection":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.disconnect()
