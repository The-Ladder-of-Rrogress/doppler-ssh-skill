# Migration Guide

Migration guide from existing SSH setups to Doppler SSH Skill.

## Table of Contents

- [Overview](#overview)
- [From Manual Configuration](#from-manual-configuration)
- [From Environment Variables](#from-environment-variables)
- [From Other Secret Managers](#from-other-secret-manors)
- [From SSH Key Files](#from-ssh-key-files)
- [From Config Files](#from-config-files)
- [Version Migration](#version-migration)
- [Rollback](#rollback)

---

## Overview

### Why Migrate?

| Before | After |
|--------|-------|
| Hardcoded secrets | Service Tokens |
| Plain text configs | Encrypted secrets |
| Manual rotation | Automated management |
| No audit trail | Full audit logging |
| Individual key files | Centralized secrets |

### Migration Paths

- Manual SSH config → Doppler SSH Skill
- Environment variables → Mount mode
- HashiCorp Vault → Doppler
- AWS Secrets Manager → Doppler
- SSH files → Doppler secrets

---

## From Manual Configuration

### Before (Traditional SSH)

```bash
# ~/.ssh/config
Host prod-db
    HostName 192.168.1.10
    User admin
    PasswordAuthentication yes
    Passwd secret123
    
Host prod-web
    HostName 192.168.1.11
    User webadmin
    IdentityFile ~/.ssh/id_ed25519_prod
```

### Migration Steps

1. **Create secrets in Doppler**:

```bash
doppler secrets set SSHMCP_HOST_PROD_DB_PASSWORD --value="secret123"
doppler secrets set SSHMCP_HOST_PROD_WEB_SSH_KEY --value="$(cat ~/.ssh/id_ed25519_prod)"
```

2. **Create configuration**:

```yaml
# config.yaml
doppler:
  project: ssh-mcp-server
  config: prod
  mode: mount

hosts:
  prod-db:
    host: 192.168.1.10
    username: admin
    auth_type: password
    
  prod-web:
    host: 192.168.1.11
    username: webadmin
    auth_type: private_key
```

3. **Update code**:

```python
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill.from_config("config.yaml")
host_config = skill.load_host_config("prod-db")
```

### After Migration

- [ ] Delete old credentials from `~/.ssh/config`
- [ ] Remove hardcoded passwords
- [ ] Test new connection
- [ ] Monitor audit logs
- [ ] Verify token permissions

---

## From Environment Variables

### Before (Environment Variables)

```python
import os

# In .env file
SSH_PASSWORD=secret123
SSH_KEY_PASSPHRASE=keypass

# In code
password = os.getenv("SSH_PASSWORD")
```

### Migration Steps

1. **Migrate secrets to Doppler**:

```bash
# Old: SSHMCP_HOST_PROD_PASSWORD
# New format:
doppler secrets set SSHMCP_HOST_PROD_PASSWORD --value="secret123"
doppler secrets set SSHMCP_HOST_PROD_KEY_PASSPHRASE --value="keypass"
```

2. **Update configuration**:

```yaml
# config.yaml
doppler:
  project: ssh-mcp-server
  config: prod
  mode: mount  # More secure than ENV
  mount_path: /run/secrets/ssh
  mount_max_reads: 1
```

3. **Update code**:

```python
# Before
import os
password = os.getenv("SSH_PASSWORD")

# After
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill(
    project="ssh-mcp-server",
    config="prod",
    mode="mount"
)

host_config = skill.load_host_config("prod")
password = host_config.password
```

4. **Remove environment variables**:

```bash
# Remove from .env
grep -v "SSH_PASSWORD" .env > .env.new
mv .env.new .env
```

### Benefits

| Aspect | Environment Variables | Doppler Mount |
|--------|---------------------|---------------|
| Security | Exposed in process | Memory-only |
| Visibility | `ps aux`可以看到 | Not visible |
| Lifecycle | Manual | Automatic |
| Rotation | Restart required | Zero-downtime |

---

## From Other Secret Managers

### From HashiCorp Vault

#### Before (Vault)

```python
import hvac

client = hvac.Client(url="https://vault.example.com", token=os.getenv("VAULT_TOKEN"))

secret = client.secrets.kv.v2.read_secret_version(
    path="ssh/prod-db",
    mount_point="secret"
)

password = secret["data"]["data"]["password"]
```

#### Migration Steps

1. **Export from Vault**:

```bash
# Export all secrets
vault kv get -format=json secret/ssh/prod-db > prod-db-secrets.json
```

2. **Import to Doppler**:

```bash
# Read JSON and set secrets
cat prod-db-secrets.json | jq -r '.data.data | to_entries[] | "\(.key)=\(.value)"' | \
while IFS='=' read -r key value; do
    doppler secrets set "SSHMCP_HOST_PROD_DB_${key^^}" --value="$value"
done
```

3. **Update code**:

```python
# Before
import hvac
client = hvac.Client(url="https://vault.example.com", token=token)

# After
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill(
    project="ssh-mcp-server",
    config="prod"
)
```

### From AWS Secrets Manager

#### Before (AWS)

```python
import boto3
import json

client = boto3.client('secretsmanager')

response = client.get_secret_value(
    SecretId='ssh/prod-db'
)

secret = json.loads(response['SecretString'])
password = secret['password']
```

#### Migration Steps

1. **Export from AWS**:

```bash
# List all secrets
aws secretsmanager list-secrets --filters Key="name",Values="ssh/"

# Get each secret
aws secretsmanager get-secret-value --secret-id ssh/prod-db --query SecretString --output text | \
jq -r 'to_entries[] | "\(.key)=\(.value)"'
```

2. **Import to Doppler** (same as above)

3. **Update code** (same as above)

---

## From SSH Key Files

### Before (SSH Key Files)

```bash
# Stored in ~/.ssh/
id_rsa          # Private key
id_rsa.pub     # Public key
id_ed25519     # Another private key
known_hosts    # Known hosts
```

### Migration Steps

1. **Export keys to Doppler**:

```bash
# For each host
doppler secrets set SSHMCP_HOST_PROD_DB_SSH_KEY --value="$(cat ~/.ssh/id_ed25519_prod)"
doppler secrets set SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE --value="keypass"
```

2. **Update code**:

```python
from doppler_ssh.ssh.key_manager import SSHKeyManager

key_manager = SSHKeyManager(doppler_skill)

# Load from Doppler
key = key_manager.load_key("prod-db")
```

3. **Backup and remove local files** (optional):

```bash
# Backup
tar -czf ssh-keys-backup.tar.gz ~/.ssh/id_*

# Remove from local
rm ~/.ssh/id_ed25519_prod
```

### Known Hosts Migration

```python
from doppler_ssh.ssh.known_hosts import KnownHosts

# Export existing
known_hosts = KnownHosts()
hosts = known_hosts.list_hosts()

# Import to new format if needed
# (Known hosts are not stored in Doppler for security)
```

---

## From Config Files

### Before (YAML/JSON Config)

```yaml
# ssh-config.yaml
hosts:
  prod-db:
    host: 192.168.1.10
    username: admin
    password: secret123
    
  prod-web:
    host: 192.168.1.11
    username: webadmin
    key_path: /home/user/.ssh/id_ed25519
```

### Migration Steps

1. **Separate secrets from config**:

```yaml
# ssh-config.yaml (no secrets)
hosts:
  prod-db:
    host: 192.168.1.10
    username: admin
    auth_type: password
    
  prod-web:
    host: 192.168.1.11
    username: webadmin
    auth_type: private_key
```

2. **Import secrets to Doppler**:

```bash
doppler secrets set SSHMCP_HOST_PROD_DB_PASSWORD --value="secret123"
```

3. **Update code to load from Doppler**:

```python
from doppler_ssh import DopplerSSHSkill

skill = DopplerSSHSkill.from_config("ssh-config.yaml")

# Load all hosts at once
configs = skill.load_all_hosts(config["hosts"])
```

---

## Version Migration

### From v1.x to v2.0

Breaking changes in v2.0:

| v1.x | v2.0 |
|------|------|
| `DopplerSkill` | `DopplerSSHSkill` |
| Default mode ENV | Default mode MOUNT |
| No token validation | Token validation enabled |
| No security manager | `SecurityManager` |
| No audit logging | Full audit logging |

### Migration Steps

1. **Update import statements**:

```python
# v1.x
from doppler_ssh import DopplerSkill

# v2.0
from doppler_ssh import DopplerSSHSkill
```

2. **Update configuration**:

```python
# v1.x
skill = DopplerSkill(project="my-project")

# v2.0
from doppler_ssh.core.config import DopplerMode

skill = DopplerSSHSkill(
    project="my-project",
    mode=DopplerMode.MOUNT  # Now default
)
```

3. **Update token handling**:

```python
# v2.0 requires Service Token
skill = DopplerSSHSkill(
    project="my-project",
    service_token="dp.st.xxx"  # Service Token required
)
```

### Compatibility Layer

For gradual migration, create wrapper:

```python
# doppler_ssh_compat.py
import warnings

class DopplerSkill(DopplerSSHSkill):
    """Compatibility wrapper for v1.x API."""
    
    def __init__(self, project: str, **kwargs):
        warnings.warn(
            "DopplerSkill is deprecated, use DopplerSSHSkill",
            DeprecationWarning
        )
        super().__init__(project=project, **kwargs)
```

---

## Rollback

### When to Rollback

- Integration test failures
- Performance regression
- Security concerns
- Unplanned downtime

### Rollback Steps

1. **Restore previous version**:

```bash
# Python package
pip install doppler-ssh-skill==1.5.0

# Or Docker
docker pull doppler-ssh:1.5.0
```

2. **Restore configuration**:

```bash
# If running v2.0 config
cp config.yaml config.yaml.v2

# Restore v1 config
cp config.yaml.v1 config.yaml
```

3. **Restore secrets access**:

```bash
# If using new secret names
doppler secrets set SSH_PASSWORD --value="$(doppler secrets get SSHMCP_HOST_PROD_DB_PASSWORD)"
```

4. **Verify rollback**:

```bash
# Test application
python -m doppler_ssh --validate
python -m doppler_ssh --test-connection
```

---

## Post-Migration

### Verify Migration

```bash
# 1. Validate configuration
python -m doppler_ssh --validate

# 2. Test secret access
python -c "
from doppler_ssh import DopplerSSHSkill
skill = DopplerSSHSkill(project='ssh-mcp-server')
config = skill.load_host_config('prod-db')
print('Password loaded:', bool(config.password))
skill.secure_clear(config)
"

# 3. Check audit logs
tail -f /var/log/doppler-ssh-audit.log
```

### Cleanup

```bash
# Remove old files
rm -f .env.old
rm -f ~/.ssh/config.old

# Remove old tokens
# (Revoke in Doppler dashboard)

# Archive backup
tar -czf migration-backup.tar.gz config.old ssh-keys-backup/
```

### Monitoring

```bash
# Watch for issues
journalctl -u doppler-ssh -f

# Check for warnings
grep -i warning /var/log/doppler-ssh.log
```

---

## Troubleshooting

### Common Issues

#### Issue: Token Not Recognized

```bash
# Check token format
echo $DOPPLER_TOKEN | cut -d. -f1
# Should start with: dp.st.
```

#### Issue: Secrets Not Found

```bash
# Check secret names
doppler secrets list | grep SSHMCP_HOST

# Should show:
# SSHMCP_HOST_PROD_DB_PASSWORD
# SSHMCP_HOST_PROD_DB_SSH_KEY
```

#### Issue: Mount Mode Not Working

```bash
# Check Doppler CLI version
doppler --version

# Update if needed
pip install --upgrade doppler-cli
```

### Get Help

- GitHub Issues: Report migration issues
- Discord: Ask in #doppler-ssh channel
- Email: support@example.com