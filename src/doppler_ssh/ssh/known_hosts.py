"""Known hosts management module."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

try:
    import paramiko
except ImportError:
    paramiko = None


class KnownHostsError(Exception):
    """Known hosts related errors."""

    pass


class KnownHosts:
    """
    Known hosts file management.

    Manages SSH known_hosts file with secure host key verification.

    Example:
        >>> known_hosts = KnownHosts()
        >>> known_hosts.add_host("server1.example.com", "192.168.1.100", host_key)
        >>> known_hosts.verify("server1.example.com", host_key)
    """

    DEFAULT_KNOWN_HOSTS = "~/.ssh/known_hosts"
    STRICT_HOST_KEY_CHECKING = True

    def __init__(
        self, known_hosts_path: Optional[str] = None, logger: Optional[logging.Logger] = None
    ):
        """
        Initialize known hosts manager.

        Args:
            known_hosts_path: Path to known_hosts file
            logger: Optional logger
        """
        self.logger = logger or logging.getLogger(__name__)

        self.known_hosts_path = Path(
            known_hosts_path or os.path.expanduser(self.DEFAULT_KNOWN_HOSTS)
        )

        self._hosts: Dict[str, List[Dict[str, any]]] = {}

        if self.known_hosts_path.exists():
            self._load()

    def _load(self) -> None:
        """Load known hosts from file."""
        try:
            with open(self.known_hosts_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue

                    parts = line.split()
                    if len(parts) < 2:
                        continue

                    hostnames = parts[0].split(",")
                    key_type = parts[1]
                    key = parts[2] if len(parts) > 2 else ""

                    for hostname in hostnames:
                        if hostname not in self._hosts:
                            self._hosts[hostname] = []

                        self._hosts[hostname].append(
                            {"key_type": key_type, "key": key, "line": line}
                        )

            self.logger.info(f"Loaded {len(self._hosts)} hosts from known_hosts")
        except Exception as e:
            self.logger.warning(f"Failed to load known_hosts: {e}")

    def _save(self) -> None:
        """Save known hosts to file."""
        lines = []

        for hostname, keys in self._hosts.items():
            for key_info in keys:
                key_type = key_info.get("key_type", "")
                key = key_info.get("key", "")
                line = f"{hostname} {key_type} {key}"
                lines.append(line)

        self.known_hosts_path.parent.mkdir(parents=True, mode=0o700)

        with open(self.known_hosts_path, "w") as f:
            f.write("\n".join(lines) + "\n")

        self.logger.info(f"Saved {len(self._hosts)} hosts to known_hosts")

    def add_host(
        self,
        hostname: str,
        ip: Optional[str] = None,
        host_key: Optional[str] = None,
        key_type: str = "ssh-ed25519",
    ) -> None:
        """
        Add host to known_hosts.

        Args:
            hostname: Hostname
            ip: Optional IP address
            host_key: Host key (base64 encoded)
            key_type: Key type
        """
        hosts_to_add = [hostname]
        if ip:
            hosts_to_add.append(ip)

        for host in hosts_to_add:
            if host not in self._hosts:
                self._hosts[host] = []

            key_info = {
                "key_type": key_type,
                "key": host_key or "",
                "line": f"{host} {key_type} {host_key or ''}",
            }

            existing = self._hosts[host]
            if not any(k.get("key") == host_key for k in existing):
                self._hosts[host].append(key_info)
                self.logger.info(f"Added host to known_hosts: {host}")

        self._save()

    def remove_host(self, hostname: str) -> None:
        """
        Remove host from known_hosts.

        Args:
            hostname: Hostname to remove
        """
        if hostname in self._hosts:
            del self._hosts[hostname]
            self.logger.info(f"Removed host from known_hosts: {hostname}")
            self._save()

    def verify(self, hostname: str, host_key: str, key_type: str = "ssh-ed25519") -> bool:
        """
        Verify host key.

        Args:
            hostname: Hostname
            host_key: Host key to verify
            key_type: Key type

        Returns:
            True if key matches

        Raises:
            KnownHostsError: If key doesn't match or strict checking enabled
        """
        if hostname not in self._hosts:
            if self.STRICT_HOST_KEY_CHECKING:
                raise KnownHostsError(
                    f"Host {hostname} not in known_hosts. Strict checking is enabled."
                )
            return True

        known_keys = self._hosts[hostname]

        for key_info in known_keys:
            if key_info.get("key") == host_key:
                return True

        if self.STRICT_HOST_KEY_CHECKING:
            raise KnownHostsError(f"Host key mismatch for {hostname}. Possible security threat!")

        return False

    def get_host_key(self, hostname: str, key_type: Optional[str] = None) -> Optional[str]:
        """
        Get host key for hostname.

        Args:
            hostname: Hostname
            key_type: Optional key type filter

        Returns:
            Host key or None
        """
        if hostname not in self._hosts:
            return None

        keys = self._hosts[hostname]

        if key_type:
            for key_info in keys:
                if key_info.get("key_type") == key_type:
                    return key_info.get("key")
            return None

        return keys[0].get("key") if keys else None

    def list_hosts(self, key_type: Optional[str] = None) -> List[Dict[str, any]]:
        """
        List all known hosts.

        Args:
            key_type: Optional key type filter

        Returns:
            List of host info dicts
        """
        result = []

        for hostname, keys in self._hosts.items():
            for key_info in keys:
                if key_type and key_info.get("key_type") != key_type:
                    continue

                result.append(
                    {
                        "hostname": hostname,
                        "key_type": key_info.get("key_type"),
                        "key": key_info.get("key"),
                    }
                )

        return result

    def has_host(self, hostname: str) -> bool:
        """
        Check if host exists in known_hosts.

        Args:
            hostname: Hostname to check

        Returns:
            True if host exists
        """
        return hostname in self._hosts

    def clear(self) -> None:
        """Clear all known hosts."""
        self._hosts = {}
        self._save()
        self.logger.info("Cleared known_hosts")

    def import_from_paramiko(self, host_keys: List[any]) -> None:
        """
        Import host keys from paramiko host keys.

        Args:
            host_keys: List of paramiko host keys
        """
        for host_key in host_keys:
            hostname = host_key.get_name()
            key_type = host_key.get_type()
            key_bytes = host_key.asbytes()
            import base64

            key_b64 = base64.b64encode(key_bytes).decode()

            self.add_host(hostname, key_type=key_type, host_key=key_b64)

        self.logger.info(f"Imported {len(host_keys)} host keys")

    def export_to_paramiko(self) -> paramiko.HostKeys:
        """
        Export to paramiko HostKeys format.

        Returns:
            paramiko HostKeys object
        """
        if paramiko is None:
            raise KnownHostsError("paramiko is required")

        host_keys = paramiko.HostKeys()

        for hostname, keys in self._hosts.items():
            for key_info in keys:
                key = key_info.get("key")
                key_type = key_info.get("key_type")

                if key:
                    host_keys.add(hostname, key_type, key)

        return host_keys

    @property
    def path(self) -> Path:
        """Get known_hosts file path."""
        return self.known_hosts_path

    @property
    def count(self) -> int:
        """Get number of hosts in known_hosts."""
        return len(self._hosts)
