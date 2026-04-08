# Doppler SSH Skill Usage Guide

Usage examples, tutorials, and common scenarios.

## Table of Contents

- [Quick Start](#quick-start)
- [Basic Usage](#basic-usage)
- [Configuration](#configuration)
- [Working with Hosts](#working-with-hosts)
- [SSH Connections](#ssh-connections)
- [Key Management](#key-management)
- [Security Best Practices](#security-best-practices)
- [Advanced Topics](#advanced-topics)
- [Troubleshooting](#troubleshooting)

---

## Quick Start

### Installation

```bash
pip install doppler-ssh-skill
```

### Basic Setup

1. Set your Doppler token:

```bash
export DOPPLER_TOKEN="dp.st.xxx"
```

2. Create a simple skill instance:

```python
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill(
    project="ssh-mcp-server",
    config="prod"
)

host_config = skill.load_host_config("prod-db")
print(f"Connected to {host_config.host}")
```

---

## Basic Usage

### Initialize Skill

```python
from doppler_ssh import DopplerSSHSkill
from doppler_ssh.core.config import DopplerMode

# Mount mode (recommended - more secure)
skill = DopplerSSHSkill(
    project="my-project",
    config="prod",
    mode=DopplerMode.MOUNT,
    mount_path="/run/secrets/ssh",
    mount_max_reads=1
)

# Environment variable mode
skill = DopplerSSHSkill(
    project="my-project",
    config="prod",
    mode=DopplerMode.ENV
)
```

### Using Context Manager

```python
with DopplerSSHSkill(
    project="my-project",
    config="prod"
) as skill:
    host_config = skill.load_host_config("prod-db")
    # Automatic cleanup on exit
```

### Load Host Configuration

```python
# Load single host
host_config = skill.load_host_config("prod-db")
print(host_config.password)

# Load multiple hosts
hosts = {
    "prod-db": {"host": "192.168.1.10", "username": "admin"},
    "prod-web": {"host": "192.168.1.11", "username": "webadmin"},
}

configs = skill.load_all_hosts(hosts)
```

---

## Configuration

### YAML Configuration File

```yaml
# config.yaml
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
```

### Load from Config File

```python
skill = DopplerSSHSkill.from_config("config.yaml")

# Override specific values
skill = DopplerSSHSkill.from_config("config.yaml", config="staging")
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| `DOPPLER_TOKEN` | Doppler Service Token |
| `DOPPLER_PROJECT` | Default project name |
| `DOPPLER_CONFIG` | Default config name |
| `DOPPLER_API_HOST` | API host override |

### Token Configuration

```python
# Via constructor
skill = DopplerSSHSkill(
    project="my-project",
    service_token="dp.st.xxx"
)

# Via environment variable
import os
os.environ["DOPPLER_TOKEN"] = "dp.st.xxx"
skill = DopplerSSHSkill(project="my-project")
```

---

## Working with Hosts

### Defining Hosts

```python
from doppler_ssh.core.config import HostConfig

# Password authentication
host = HostConfig(
    name="prod-db",
    host="192.168.1.10",
    port=22,
    username="admin",
    auth_type="password",
    auth_source="doppler"
)

# Key authentication
host = HostConfig(
    name="prod-db",
    host="192.168.1.10",
    username="admin",
    auth_type="private_key",
    private_key_path="/home/user/.ssh/id_ed25519"
)
```

### Manual Secret Injection

```python
host = HostConfig(
    name="prod-db",
    host="192.168.1.10",
    username="admin"
)

# Inject secrets manually
host.password = "secret123"
host.sudo_password = "admin456"

# Or from Doppler
doppler_config = skill.load_host_config("prod-db")
host.password = doppler_config.password
```

### Clear Secrets

```python
# Clear when done
skill.secure_clear(host_config)

# Or use HostConfig method
host_config.clear_secrets()
```

---

## SSH Connections

### Basic Connection

```python
from doppler_ssh.ssh.connection import SSHConnection

# Create connection with Doppler integration
conn = SSHConnection(skill)

# Connect to host
client = conn.connect(
    host="192.168.1.10",
    username="admin"
)

# Execute command
stdin, stdout, stderr = client.exec_command("hostname")
print(stdout.read().decode())

conn.disconnect()
```

### Using Context Manager

```python
with SSHConnection(skill) as conn:
    client = conn.connect("192.168.1.10", username="admin")
    result = conn.execute("ls -la /var/log")
    print(result["stdout"])
```

### Sudo Commands

```python
with SSHConnection(skill) as conn:
    conn.connect("192.168.1.10", username="admin")
    
    # Execute with sudo
    result = conn.execute("apt update", sudo=True)
    print(result["stdout"])
```

### File Transfer

```python
with SSHConnection(skill) as conn:
    conn.connect("192.168.1.10", username="admin")
    
    # Open SFTP
    sftp = conn.open_sftp()
    
    # Upload file
    sftp.put("/local/file.txt", "/remote/file.txt")
    
    # Download file
    sftp.get("/remote/file.txt", "/local/file.txt")
```

### Port Forwarding

```python
with SSHConnection(skill) as conn:
    conn.connect("192.168.1.10", username="admin")
    
    # Forward local port to remote
    listener = conn.forward_local(3306, "localhost", 3306)
```

---

## Key Management

### Load SSH Keys

```python
from doppler_ssh.ssh.key_manager import SSHKeyManager

key_manager = SSHKeyManager(skill)

# Load key from file
key = key_manager.load_key("prod-db", key_type="ed25519")

# Load from Doppler
key = key_manager.load_key("prod-db")

# Get public key
pub_key = key_manager.load_public_key("prod-db")
```

### Generate New Key

```python
# Generate new key
keys = key_manager.generate_key(
    "new-server",
    key_type="ed25519",
    key_size=4096,
    comment="new-server@example.com"
)

print(keys["private_key"])
print(keys["public_key"])

# Save to file
key_manager.save_key("new-server", keys["private_key"])
```

### Export to Doppler

```python
# Export key to Doppler format
exported = key_manager.export_to_doppler("prod-db", key_type="ed25519")

print(exported["ssh_key_base64"])
print(exported["ssh_public_key_base64"])
```

### List Keys

```python
keys = key_manager.list_keys()

for key in keys:
    print(f"{key['name']} - {key['type']}")
```

---

## Advanced Topics

### Cache Management

```python
# Get cache statistics
stats = skill.get_cache_stats()
print(f"Active: {stats['active_entries']}")
print(f"TTL: {stats['ttl_seconds']}s")

# Clear cache
count = skill.clear_cache()
print(f"Cleared {count} entries")
```

### Validation

```python
# Validate setup
result = skill.validate_setup()

if result["valid"]:
    print("Setup is valid")
else:
    print("Errors:", result["errors"])

print("Warnings:", result["warnings"])
```

### Secret Resolution

```python
from doppler_ssh.core.resolver import SecretResolver

resolver = SecretResolver()

# Normalize host name
normalized = resolver.normalize_name("prod-db-01")
# "PROD_DB_01"

# Build secret name
secret_name = resolver.build_secret_name("prod-db", "password")
# "SSHMCP_HOST_PROD_DB_PASSWORD"

# Get all secrets for host
all_secrets = resolver.get_all_secret_names("prod-db")
# {"password": "SSHMCP_HOST_PROD_DB_PASSWORD", ...}
```

### Doppler Client Usage

```python
from doppler_ssh.doppler.client import DopplerClient

client = DopplerClient(
    token="dp.st.xxx",
    project="my-project",
    config="prod"
)

# Get single secret
secret = client.get_secret("MY_SECRET")

# Get all secrets
secrets = client.get_secrets()

# List projects
projects = client.list_projects()

# List configs
configs = client.list_configs()

client.close()
```

### Mount Mode

```python
from doppler_ssh.doppler.mounter import DopplerMounter

mounter = DopplerMounter(
    mount_path="/run/secrets/ssh",
    max_reads=1
)

# Setup mount directory
mounter.setup_mount()

# Generate template
template_path = mounter.generate_ssh_key_template("prod-db")

# Build command
cmd = mounter.build_command(
    project="my-project",
    config="prod",
    command=["python", "app.py"]
)

# Run with mounted secrets
result = mounter.run(
    project="my-project",
    config="prod",
    command=["python", "app.py"]
)
```

---

## Security Best Practices

### Use Service Tokens

```python
# Good: Service Token
skill = DopplerSSHSkill(
    project="my-project",
    service_token="dp.st.xxx"  # Starts with dp.st.
)

# Avoid: Personal Token
# service_token="dp.pt.xxx"  # Warning issued
```

### Validate Configuration

```python
result = skill.validate_setup()

if result["warnings"]:
    for warning in result["warnings"]:
        print(f"Warning: {warning}")
```

### Clear Secrets Promptly

```python
# Always clear when done
host_config = skill.load_host_config("prod-db")
try:
    # Use secrets
    pass
finally:
    skill.secure_clear(host_config)
```

### Use Mount Mode

```python
# More secure than ENV mode
skill = DopplerSSHSkill(
    project="my-project",
    mode=DopplerMode.MOUNT,  # Secrets in memory, not env vars
    mount_max_reads=1  # Limit reads
)
```

---

## Troubleshooting

### Token Issues

```python
# Verify token type
from doppler_ssh.core.security import SecurityManager

security = SecurityManager()
token_type = security.validate_token_type("dp.st.xxx")
print(f"Token type: {token_type}")
```

### Secret Not Found

```python
# Check secret naming
resolver = SecretResolver()
secret_name = resolver.build_secret_name("prod-db", "password")

# Validate name
if resolver.is_valid_secret_name(secret_name):
    print("Valid secret name")
else:
    print("Invalid secret name")
```

### Connection Issues

```python
# Debug connection
import logging

logging.basicConfig(level=logging.DEBUG)

conn = SSHConnection(skill)
conn.connect("192.168.1.10", username="admin")
```

### Cache Issues

```python
# Check cache stats
stats = skill.get_cache_stats()
print(f"Entries: {stats['total_entries']}")
print(f"Active: {stats['active_entries']}")

# Check TTL remaining
remaining = skill.cache.get_ttl_remaining("key")
print(f"TTL remaining: {remaining}s")
```

### Validation Errors

```python
# Validate configuration
config.validate()

# Validate host config
if host_config.has_auth_configured():
    print("Auth configured")
else:
    print("Auth not configured")
```

---

## Examples

### Complete Example

```python
#!/usr/bin/env python3
"""Complete usage example."""

import os
from doppler_ssh import DopplerSSHSkill
from doppler_ssh.ssh.connection import SSHConnection

# Set token
os.environ["DOPPLER_TOKEN"] = "dp.st.xxx"

# Initialize
with DopplerSSHSkill(
    project="ssh-mcp-server",
    config="prod",
    mode="mount"
) as skill:
    
    # Validate
    result = skill.validate_setup()
    if not result["valid"]:
        print(f"Setup errors: {result['errors']}")
        return
    
    # Load host
    host = skill.load_host_config("prod-db")
    
    # Connect
    with SSHConnection(skill) as conn:
        client = conn.connect(
            host=host.host,
            username=host.username
        )
        
        # Execute
        result = conn.execute("whoami")
        print(result["stdout"])
        
        # Clear secrets
        skill.secure_clear(host)
```

### Batch Operations

```python
"""Batch host operations."""

hosts = {
    "db-1": {"host": "192.168.1.10"},
    "db-2": {"host": "192.168.1.11"},
    "web-1": {"host": "192.168.1.20"},
}

with DopplerSSHSkill(project="my-project") as skill:
    configs = skill.load_all_hosts(hosts)
    
    for name, config in configs.items():
        print(f"Host: {name} - {config.host}")
```

### Scheduled Task

```python
"""Scheduled secret rotation check."""

import time
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill(project="my-project", config="prod")

while True:
    stats = skill.get_cache_stats()
    
    if stats["active_entries"] == 0:
        print("Cache empty, refreshing...")
        config = skill.load_host_config("prod-db")
        # Do something
    
    time.sleep(60)