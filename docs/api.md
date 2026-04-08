# Doppler SSH Skill API Reference

Comprehensive API documentation for all public classes and methods.

## Table of Contents

- [DopplerSSHSkill](#dopplersshskill)
- [DopplerConfig](#dopplerconfig)
- [HostConfig](#hostconfig)
- [DopplerClient](#dopplerclient)
- [DopplerMounter](#dopplermounter)
- [SecretResolver](#secretresolver)
- [SecurityManager](#securitymanager)
- [SecretCache](#secrecache)
- [SSHKeyManager](#sshkeymanager)
- [SSHConnection](#sshconnection)
- [KnownHosts](#knownhosts)

---

## DopplerSSHSkill

Main skill class for SSH MCP Server integration with Doppler.

```python
from doppler_ssh import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode
```

### Constructor

```python
def __init__(
    self,
    project: str,
    config: str = "dev",
    mode: DopplerMode = DopplerMode.MOUNT,
    mount_path: Optional[str] = None,
    mount_max_reads: int = 1,
    service_token: Optional[str] = None,
    api_host: Optional[str] = None,
    timeout: int = 30,
    cache_ttl: int = 300,
    logger: Optional[logging.Logger] = None
)
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|--------|------------|
| `project` | `str` | Required | Doppler project name |
| `config` | `str` | `"dev"` | Doppler config name (dev/staging/prod) |
| `mode` | `DopplerMode` | `MOUNT` | Operation mode |
| `mount_path` | `Optional[str]` | `"/run/secrets/ssh"` | Mount point path (mount mode only) |
| `mount_max_reads` | `int` | `1` | Max file reads per secret |
| `service_token` | `Optional[str]` | `None` | Doppler Service Token |
| `api_host` | `Optional[str]` | `None` | Doppler API host |
| `timeout` | `int` | `30` | API timeout in seconds |
| `cache_ttl` | `int` | `300` | Cache TTL in seconds |
| `logger` | `Optional[Logger]` | `None` | Custom logger |

### Class Methods

#### from_config

Create instance from YAML config file.

```python
@classmethod
def from_config(
    cls,
    config_path: Union[str, Path],
    **overrides
) -> "DopplerSSHSkill"
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|------------|
| `config_path` | `Union[str, Path]` | Path to YAML config file |
| `**overrides` | Any | Override config values |

**Returns:** `DopplerSSHSkill` instance

**Example:**

```python
skill = DopplerSSHSkill.from_config("config.yaml")
skill = DopplerSSHSkill.from_config("config.yaml", config="prod")
```

### Instance Methods

#### load_host_config

Load host configuration with injected Doppler secrets.

```python
def load_host_config(self, host_name: str) -> HostConfig
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|------------|
| `host_name` | `str` | Host identifier |

**Returns:** `HostConfig` with injected secrets

**Example:**

```python
host_config = skill.load_host_config("prod-db")
print(host_config.password)  # Secret from Doppler
```

#### load_all_hosts

Load multiple host configurations.

```python
def load_all_hosts(
    self,
    host_configs: Dict[str, Dict[str, Any]]
) -> Dict[str, HostConfig]
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|------------|
| `host_configs` | `Dict[str, Dict[str, Any]]` | {host_name: config_dict} |

**Returns:** `{host_name: HostConfig}` dictionary

#### secure_clear

Securely clear secrets from HostConfig.

```python
def secure_clear(self, host_config: HostConfig) -> None
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|------------|
| `host_config` | `HostConfig` | Host configuration to clear |

#### generate_mount_template

Generate Doppler mount template for host.

```python
def generate_mount_template(self, host_name: str) -> str
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|------------|
| `host_name` | `str` | Host name |

**Returns:** Template content as string

#### validate_setup

Validate Doppler configuration.

```python
def validate_setup(self) -> Dict[str, Any]
```

**Returns:** Validation result with keys: `valid`, `errors`, `warnings`, `info`

#### get_cache_stats

Get cache statistics.

```python
def get_cache_stats(self) -> Dict[str, Any]
```

**Returns:** Cache stats dictionary

#### clear_cache

Clear all cached secrets.

```python
def clear_cache(self) -> int
```

**Returns:** Number of entries cleared

#### close

Close and cleanup resources.

```python
def close(self) -> None
```

### Context Manager

```python
with DopplerSSHSkill(project="my-project") as skill:
    host_config = skill.load_host_config("prod-db")
    # Auto cleanup on exit
```

---

## DopplerConfig

Doppler configuration data class.

```python
from doppler_ssh.core.config import DopplerConfig, DopplerMode
```

### Attributes

| Attribute | Type | Default | Description |
|-----------|------|---------|------------|
| `enabled` | `bool` | `True` | Whether Doppler is enabled |
| `mode` | `DopplerMode` | `MOUNT` | Operation mode |
| `project` | `str` | `""` | Doppler project name |
| `config` | `str` | `"dev"` | Config name |
| `mount_path` | `str` | `"/run/secrets/ssh"` | Mount point |
| `mount_max_reads` | `int` | `1` | Max reads |
| `service_token` | `Optional[str]` | `None` | Service token |
| `api_host` | `str` | `"https://api.doppler.com"` | API host |
| `timeout` | `int` | `30` | Timeout |
| `cache_ttl` | `int` | `300` | Cache TTL |

### Class Methods

#### from_dict

Create from dictionary.

```python
@classmethod
def from_dict(cls, data: Dict[str, Any]) -> "DopplerConfig"
```

#### from_yaml

Load from YAML file.

```python
@classmethod
def from_yaml(cls, path: Union[str, Path]) -> "DopplerConfig"
```

### Instance Methods

#### to_dict

Convert to dictionary.

```python
def to_dict(self) -> Dict[str, Any]
```

**Note:** `service_token` is not included for security.

#### validate

Validate configuration.

```python
def validate(self) -> None
```

**Raises:** `ValueError` if invalid

---

## HostConfig

SSH host configuration with secrets.

```python
from doppler_ssh.core.config import HostConfig
```

### Attributes

| Attribute | Type | Description |
|-----------|------|------------|
| `name` | `str` | Host name |
| `host` | `str` | Host address |
| `port` | `int` | SSH port (default: 22) |
| `username` | `str` | SSH username |
| `auth_type` | `str` | "password" or "private_key" |
| `auth_source` | `str` | "doppler", "config", "env" |
| `secret_prefix` | `str` | Secret name prefix |
| `mount_name` | `str` | Mount subdirectory name |
| `private_key_path` | `Optional[str]` | Private key path |
| `description` | `Optional[str]` | Host description |

### Runtime Secrets (Properties)

| Property | Type | Description |
|----------|------|------------|
| `password` | `Optional[str]` | SSH password |
| `key_passphrase` | `Optional[str]` | Key passphrase |
| `sudo_password` | `Optional[str]` | Sudo password |
| `ssh_key` | `Optional[str]` | SSH private key |

### Instance Methods

#### clear_secrets

Clear all secrets from memory.

```python
def clear_secrets(self) -> None
```

#### has_auth_configured

Check if authentication is configured.

```python
def has_auth_configured(self) -> bool
```

#### from_dict

Create from dictionary.

```python
@classmethod
def from_dict(cls, name: str, data: Dict[str, Any]) -> "HostConfig"
```

#### to_dict

Convert to dictionary.

```python
def to_dict(self, include_secrets: bool = False) -> Dict[str, Any]
```

---

## DopplerClient

Doppler API client.

```python
from doppler_ssh.doppler.client import DopplerClient
```

### Constructor

```python
def __init__(
    self,
    token: Optional[str] = None,
    api_host: Optional[str] = None,
    timeout: int = 30,
    project: Optional[str] = None,
    config: Optional[str] = None
)
```

### Instance Methods

#### get_secret

Fetch single secret.

```python
def get_secret(
    self,
    name: str,
    project: Optional[str] = None,
    config: Optional[str] = None
) -> Optional[str]
```

#### get_secrets

Fetch all secrets for config.

```python
def get_secrets(
    self,
    project: Optional[str] = None,
    config: Optional[str] = None
) -> Dict[str, str]
```

#### list_projects

List all accessible projects.

```python
def list_projects(self) -> List[Dict[str, Any]]
```

#### list_configs

List configs in project.

```python
def list_configs(
    self,
    project: Optional[str] = None
) -> List[Dict[str, Any]]
```

#### close

Close HTTP client.

```python
def close(self) -> None
```

### Exceptions

| Exception | Description |
|----------|------------|
| `DopplerError` | General API error |
| `DopplerAuthError` | Authentication failed |
| `DopplerNotFoundError` | Resource not found |

---

## DopplerMounter

File mounting manager for secure secret access.

```python
from doppler_ssh.doppler.mounter import DopplerMounter
```

### Constructor

```python
def __init__(
    self,
    mount_path: Union[str, Path] = "/run/secrets/ssh",
    max_reads: int = 1,
    template_path: Optional[Path] = None
)
```

### Instance Methods

#### setup_mount

Create mount directory.

```python
def setup_mount(self) -> Path
```

#### build_command

Build doppler run command.

```python
def build_command(
    self,
    project: str,
    config: str,
    command: List[str],
    doppler_token: Optional[str] = None
) -> List[str]
```

#### run

Execute with mounted secrets.

```python
def run(
    self,
    project: str,
    config: str,
    command: List[str],
    doppler_token: Optional[str] = None,
    **kwargs
) -> subprocess.CompletedProcess
```

#### generate_template

Generate mount template.

```python
def generate_template(
    self,
    secrets: Dict[str, str],
    output_path: Optional[Path] = None
) -> Path
```

#### read_secret

Read secret from mount point.

```python
def read_secret(
    self,
    host_name: str,
    secret_type: str
) -> Optional[str]
```

#### read_all_secrets

Read all secrets for host.

```python
def read_all_secrets(self, host_name: str) -> Dict[str, str]
```

#### cleanup

Cleanup mount point.

```python
def cleanup(self) -> None
```

---

## SecretResolver

Secret name resolver.

```python
from doppler_ssh.core.resolver import SecretResolver
```

### Static Methods

#### normalize_name

Normalize host name to environment variable format.

```python
@staticmethod
def normalize_name(name: str) -> str
```

**Example:**

```python
SecretResolver.normalize_name("prod-db-01")  # "PROD_DB_01"
```

### Instance Methods

#### build_secret_name

Build secret name.

```python
def build_secret_name(
    self,
    host_name: str,
    secret_type: str
) -> str
```

#### parse_secret_name

Parse secret name.

```python
def parse_secret_name(
    self,
    secret_name: str
) -> Tuple[str, str]
```

#### get_all_secret_names

Get all secret names for host.

```python
def get_all_secret_names(
    self,
    host_name: str
) -> dict[str, str]
```

#### is_valid_secret_name

Validate secret name format.

```python
def is_valid_secret_name(self, secret_name: str) -> bool
```

### Secret Types

```python
SECRET_TYPES = {
    "password": "PASSWORD",
    "key_passphrase": "KEY_PASSPHRASE",
    "sudo_password": "SUDO_PASSWORD",
    "ssh_key": "SSH_KEY",
}
```

---

## SecurityManager

Security utilities.

```python
from doppler_ssh.core.security import SecurityManager
```

### Constructor

```python
def __init__(self, logger: Optional[logging.Logger] = None)
```

### Validation Methods

#### validate_secret_name

Validate secret name doesn't contain dangerous variables.

```python
def validate_secret_name(self, name: str) -> bool
```

**Raises:** `SecurityError` if dangerous substring found

#### validate_token_type

Detect and validate token type.

```python
def validate_token_type(self, token: str) -> str
```

**Returns:** "Service Token", "Personal Token", or "CLI Token"

**Raises:** `SecurityWarning` for Personal Token

### Memory Safety Methods

#### secure_clear_string

Overwrite string in memory.

```python
def secure_clear_string(self, s: str) -> None
```

#### secure_clear_dict

Clear dictionary values.

```python
def secure_clear_dict(self, d: Dict[str, Optional[str]]) -> None
```

#### secure_clear_list

Clear list values.

```python
def secure_clear_list(self, lst: list[str]) -> None
```

### Masking Methods

#### mask_secret

Mask secret for display.

```python
def mask_secret(
    self,
    secret: str,
    visible_chars: int = 2
) -> str
```

**Example:**

```python
security.mask_secret("mysecret")  # "my***et"
```

#### mask_secrets_in_logs

Mask secrets in log text.

```python
def mask_secrets_in_logs(
    self,
    text: str,
    secrets: Dict[str, Optional[str]]
) -> str
```

#### redact_sensitive_patterns

Redact sensitive patterns from text.

```python
def redact_sensitive_patterns(self, text: str) -> str
```

### Audit Methods

#### log_access

Log secret access.

```python
def log_access(
    self,
    host_name: str,
    secret_type: str,
    user: Optional[str] = None
) -> None
```

### Utility Methods

#### hash_secret

Hash secret.

```python
def hash_secret(
    self,
    secret: str,
    algorithm: str = "sha256"
) -> str
```

#### generate_secure_id

Generate secure random ID.

```python
def generate_secure_id(self, length: int = 16) -> str
```

### Class Attributes

#### DANGEROUS_ENV_VARS

Set of dangerous environment variable names that could lead to RCE.

#### SENSITIVE_PATTERNS

List of regex patterns for sensitive data.

### Exceptions

| Exception | Description |
|----------|------------|
| `SecurityError` | Security violation |
| `SecurityWarning` | Security warning |

---

## SecretCache

In-memory secret cache.

```python
from doppler_ssh.core.cache import SecretCache
```

### Constructor

```python
def __init__(
    self,
    ttl: int = 300,
    max_reads: Optional[int] = None,
    cleanup_interval: int = 60
)
```

### Instance Methods

#### get

Get cached value.

```python
def get(self, key: str) -> Optional[T]
```

#### set

Set cache value.

```python
def set(
    self,
    key: str,
    value: T,
    ttl: Optional[int] = None
) -> None
```

#### delete

Delete entry.

```python
def delete(self, key: str) -> bool
```

#### clear

Clear all entries.

```python
def clear(self) -> int
```

#### clear_secrets

Secure clear with memory overwrite.

```python
def clear_secrets(
    self,
    security_manager: Optional[SecurityManager] = None
) -> int
```

#### has

Check if key exists.

```python
def has(self, key: str) -> bool
```

#### keys

Get all active keys.

```python
def keys(self) -> list[str]
```

#### stats

Get cache statistics.

```python
def stats(self) -> dict
```

#### get_ttl_remaining

Get remaining TTL.

```python
def get_ttl_remaining(self, key: str) -> Optional[float]
```

---

## SSHKeyManager

SSH key manager.

```python
from doppler_ssh.ssh.key_manager import SSHKeyManager
```

### Constructor

```python
def __init__(
    self,
    doppler_skill: Optional["DopplerSSHSkill"] = None,
    key_dir: Optional[str] = None,
    logger: Optional[logging.Logger] = None
)
```

### Instance Methods

#### load_key

Load private key.

```python
def load_key(
    self,
    host_name: str,
    key_type: str = "ed25519"
) -> Optional[str]
```

#### load_public_key

Load public key.

```python
def load_public_key(
    self,
    host_name: str,
    key_type: str = "ed25519"
) -> Optional[str]
```

#### save_key

Save key to file.

```python
def save_key(
    self,
    host_name: str,
    private_key: str,
    key_type: str = "ed25519",
    overwrite: bool = False
) -> Path
```

#### generate_key

Generate new SSH key.

```python
def generate_key(
    self,
    host_name: str,
    key_type: str = "ed25519",
    key_size: int = 4096,
    comment: Optional[str] = None
) -> Dict[str, str]
```

#### delete_key

Delete key.

```python
def delete_key(
    self,
    host_name: str,
    key_type: str = "ed25519"
) -> None
```

#### list_keys

List all keys.

```python
def list_keys(self) -> List[Dict[str, any]]
```

### Exceptions

| Exception | Description |
|----------|------------|
| `SSHKeyError` | Key operation error |

---

## SSHConnection

SSH connection wrapper.

```python
from doppler_ssh.ssh.connection import SSHConnection
```

### Constructor

```python
def __init__(
    self,
    doppler_skill: Optional["DopplerSSHSkill"] = None,
    key_manager: Optional[SSHKeyManager] = None,
    logger: Optional[logging.Logger] = None,
    timeout: int = 30
)
```

### Instance Methods

#### connect

Connect to SSH server.

```python
def connect(
    self,
    host: str,
    port: int = 22,
    username: Optional[str] = None,
    password: Optional[str] = None,
    key_type: str = "ed25519",
    use_key: bool = True,
    sudo_password: Optional[str] = None
) -> paramiko.SSHClient
```

#### disconnect

Disconnect.

```python
def disconnect(self) -> None
```

#### exec_command

Execute command.

```python
def exec_command(
    self,
    command: str,
    timeout: Optional[int] = None,
    sudo: bool = False
) -> tuple[Any, Any, Any]
```

#### execute

Execute and return result.

```python
def execute(
    self,
    command: str,
    timeout: Optional[int] = None,
    sudo: bool = False
) -> Dict[str, Any]
```

#### open_sftp

Open SFTP session.

```python
def open_sftp(self) -> Any
```

#### check_connection

Check if connected.

```python
def check_connection(self) -> bool
```

#### get_transport

Get transport layer.

```python
def get_transport(self) -> Optional[paramiko.Transport]
```

#### forward_local

Forward local port.

```python
def forward_local(
    self,
    local_port: int,
    remote_host: str,
    remote_port: int
) -> Any
```

### Properties

| Property | Type | Description |
|----------|------|------------|
| `is_connected` | `bool` | Connection status |

### Exceptions

| Exception | Description |
|----------|------------|
| `SSHConnectionError` | Connection error |

---

## KnownHosts

Known hosts file manager.

```python
from doppler_ssh.ssh.known_hosts import KnownHosts
```

### Constructor

```python
def __init__(
    self,
    known_hosts_path: Optional[str] = None,
    logger: Optional[logging.Logger] = None
)
```

### Instance Methods

#### add_host

Add host to known_hosts.

```python
def add_host(
    self,
    hostname: str,
    ip: Optional[str] = None,
    host_key: Optional[str] = None,
    key_type: str = "ssh-ed25519"
) -> None
```

#### remove_host

Remove host.

```python
def remove_host(self, hostname: str) -> None
```

#### verify

Verify host key.

```python
def verify(
    self,
    hostname: str,
    host_key: str,
    key_type: str = "ssh-ed25519"
) -> bool
```

#### get_host_key

Get host key.

```python
def get_host_key(
    self,
    hostname: str,
    key_type: Optional[str] = None
) -> Optional[str]
```

#### list_hosts

List all hosts.

```python
def list_hosts(
    self,
    key_type: Optional[str] = None
) -> List[Dict[str, any]]
```

#### has_host

Check if host exists.

```python
def has_host(self, hostname: str) -> bool
```

#### clear

Clear all hosts.

```python
def clear(self) -> None
```

### Properties

| Property | Type | Description |
|----------|------|------------|
| `path` | `Path` | File path |
| `count` | `int` | Host count |

### Exceptions

| Exception | Description |
|----------|------------|
| `KnownHostsError` | Operation error |

---

## Enums

### DopplerMode

```python
from doppler_ssh.core.config import DopplerMode

DopplerMode.ENV       # Environment variable mode
DopplerMode.MOUNT     # File mount mode (recommended)
```

---

## Error Classes

| Class | Module | Description |
|-------|--------|-------------|
| `SecurityError` | `doppler_ssh.core.security` | Security violation |
| `SecurityWarning` | `doppler_ssh.core.security` | Security warning |
| `DopplerError` | `doppler_ssh.doppler.client` | API error |
| `DopplerAuthError` | `doppler_ssh.doppler.client` | Auth error |
| `DopplerNotFoundError` | `doppler_ssh.doppler.client` | Not found |
| `SSHKeyError` | `doppler_ssh.ssh.key_manager` | Key error |
| `SSHConnectionError` | `doppler_ssh.ssh.connection` | Connection error |
| `KnownHostsError` | `doppler_ssh.ssh.known_hosts` | Known hosts error |