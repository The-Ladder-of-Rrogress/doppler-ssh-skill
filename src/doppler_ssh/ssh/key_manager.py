"""SSH key management module."""

from __future__ import annotations

import base64
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

from doppler_ssh.core.security import SecurityManager


class SSHKeyError(Exception):
    """SSH key related errors."""

    pass


class SSHKeyManager:
    """
    SSH key manager for generating, loading, and managing SSH keys.

    Integrates with Doppler for secure key storage and retrieval.

    Example:
        >>> key_manager = SSHKeyManager(doppler_skill)
        >>> key = key_manager.load_key("prod-db")
        >>> key_manager.generate_key("new-server", key_type="ed25519")
    """

    SUPPORTED_KEY_TYPES = ["rsa", "ed25519", "ecdsa"]

    def __init__(
        self,
        doppler_skill: Optional["DopplerSSHSkill"] = None,
        key_dir: Optional[str] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Initialize SSH key manager.

        Args:
            doppler_skill: Optional DopplerSSHSkill instance for key storage
            key_dir: Directory to store SSH keys
            logger: Optional logger
        """
        self.doppler_skill = doppler_skill
        self.key_dir = Path(key_dir) if key_dir else Path.home() / ".ssh"
        self.logger = logger or logging.getLogger(__name__)
        self.security = SecurityManager(self.logger)

        self._ensure_key_dir()

    def _ensure_key_dir(self) -> None:
        """Ensure key directory exists with correct permissions."""
        if not self.key_dir.exists():
            self.key_dir.mkdir(parents=True, mode=0o700)
            self.logger.info(f"Created key directory: {self.key_dir}")

    def load_key(self, host_name: str, key_type: str = "ed25519") -> Optional[str]:
        """
        Load SSH key for given host.

        Args:
            host_name: Host name
            key_type: Key type (rsa, ed25519, ecdsa)

        Returns:
            Private key content or None
        """
        if key_type not in self.SUPPORTED_KEY_TYPES:
            raise SSHKeyError(f"Unsupported key type: {key_type}")

        key_path = self.key_dir / self._get_key_filename(host_name, key_type)

        if not key_path.exists():
            if self.doppler_skill:
                return self._load_from_doppler(host_name, key_type)
            return None

        with open(key_path, "r") as f:
            return f.read()

    def _load_from_doppler(self, host_name: str, key_type: str) -> Optional[str]:
        """Load key from Doppler."""
        try:
            host_config = self.doppler_skill.load_host_config(host_name)
            return host_config.ssh_key
        except Exception as e:
            self.logger.warning(f"Failed to load key from Doppler: {e}")
            return None

    def load_public_key(self, host_name: str, key_type: str = "ed25519") -> Optional[str]:
        """
        Load public key for given host.

        Args:
            host_name: Host name
            key_type: Key type

        Returns:
            Public key content or None
        """
        key_path = self.key_dir / self._get_key_filename(host_name, key_type, public=True)

        if not key_path.exists():
            return None

        with open(key_path, "r") as f:
            return f.read().strip()

    def save_key(
        self, host_name: str, private_key: str, key_type: str = "ed25519", overwrite: bool = False
    ) -> Path:
        """
        Save SSH key to file.

        Args:
            host_name: Host name
            private_key: Private key content
            key_type: Key type
            overwrite: Whether to overwrite existing key

        Returns:
            Path to saved key
        """
        key_path = self.key_dir / self._get_key_filename(host_name, key_type)

        if key_path.exists() and not overwrite:
            raise SSHKeyError(f"Key already exists: {key_path}")

        key_path.write_text(private_key, mode=0o600)
        self.logger.info(f"Saved SSH key: {key_path}")

        return key_path

    def generate_key(
        self,
        host_name: str,
        key_type: str = "ed25519",
        key_size: int = 4096,
        comment: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Generate new SSH key.

        Args:
            host_name: Host name
            key_type: Key type (rsa, ed25519, ecdsa)
            key_size: Key size (for RSA)
            comment: Optional key comment

        Returns:
            Dict with 'private_key' and 'public_key'
        """
        import subprocess

        if key_type not in self.SUPPORTED_KEY_TYPES:
            raise SSHKeyError(f"Unsupported key type: {key_type}")

        key_path = self.key_dir / self._get_key_filename(host_name, key_type)

        if key_path.exists():
            raise SSHKeyError(f"Key already exists: {key_path}")

        cmd = ["ssh-keygen", "-t", key_type, "-f", str(key_path), "-N", ""]

        if key_type == "rsa":
            cmd.extend(["-b", str(key_size)])

        if comment:
            cmd.extend(["-C", comment])
        else:
            cmd.extend(["-C", f"{host_name}@doppler-ssh"])

        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            raise SSHKeyError(f"Failed to generate key: {e.stderr.decode()}") from e

        self.logger.info(f"Generated SSH key: {key_path}")

        private_key = key_path.read_text()
        public_key = (key_path.with_suffix(".pub")).read_text()

        return {"private_key": private_key, "public_key": public_key.strip()}

    def delete_key(self, host_name: str, key_type: str = "ed25519") -> None:
        """
        Delete SSH key.

        Args:
            host_name: Host name
            key_type: Key type
        """
        key_path = self.key_dir / self._get_key_filename(host_name, key_type)
        pub_key_path = key_path.with_suffix(".pub")

        if key_path.exists():
            key_path.unlink()
            self.logger.info(f"Deleted SSH key: {key_path}")

        if pub_key_path.exists():
            pub_key_path.unlink()

    def list_keys(self) -> List[Dict[str, any]]:
        """
        List all SSH keys in key directory.

        Returns:
            List of key info dicts
        """
        keys = []

        for key_file in self.key_dir.glob("*.pub"):
            key_path = key_file.with_suffix("")

            if key_path.exists():
                stat = key_path.stat()

                keys.append(
                    {
                        "name": key_path.name,
                        "type": self._detect_key_type(key_path),
                        "size": stat.st_size,
                        "modified": stat.st_mtime,
                        "path": str(key_path),
                    }
                )

        return keys

    def _get_key_filename(self, host_name: str, key_type: str, public: bool = False) -> str:
        """Get key filename for host."""
        suffix = ".pub" if public else ""
        return f"id_{key_type}_{host_name}{suffix}"

    def _detect_key_type(self, key_path: Path) -> str:
        """Detect key type from key file."""
        content = key_path.read_text()

        if "RSA" in content:
            return "rsa"
        elif "ED25519" in content:
            return "ed25519"
        elif "ECDSA" in content:
            return "ecdsa"

        return "unknown"

    def export_to_doppler(self, host_name: str, key_type: str = "ed25519") -> Dict[str, str]:
        """
        Export key to Doppler format.

        Args:
            host_name: Host name
            key_type: Key type

        Returns:
            Dict with base64 encoded keys
        """
        private_key = self.load_key(host_name, key_type)
        public_key = self.load_public_key(host_name, key_type)

        if not private_key or not public_key:
            raise SSHKeyError(f"Key not found: {host_name}")

        return {
            "ssh_key": private_key,
            "ssh_public_key": public_key,
            "ssh_key_base64": base64.b64encode(private_key.encode()).decode(),
            "ssh_public_key_base64": base64.b64encode(public_key.encode()).decode(),
        }
