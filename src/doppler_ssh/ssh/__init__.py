"""SSH module for Doppler SSH Skill.

Provides SSH key management, connection handling, and known_hosts management
with integrated Doppler secret management.

Submodules:
- key_manager: SSH key generation, loading, and management
- connection: SSH connection wrapper with Doppler authentication
- known_hosts: Known hosts file management
"""

from doppler_ssh.ssh.connection import SSHConnection, SSHConnectionError
from doppler_ssh.ssh.key_manager import SSHKeyManager, SSHKeyError
from doppler_ssh.ssh.known_hosts import KnownHosts, KnownHostsError

__all__ = [
    "SSHConnection",
    "SSHConnectionError",
    "SSHKeyManager",
    "SSHKeyError",
    "KnownHosts",
    "KnownHostsError",
]
