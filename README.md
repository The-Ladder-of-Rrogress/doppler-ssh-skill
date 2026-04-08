# Doppler SSH Skill

企业级 SSH 密钥管理方案，为 SSH MCP Server 提供安全的密钥管理。

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## 特性

- 🔐 **Service Token 认证** - 生产环境推荐，最小权限原则
- 📁 **文件挂载模式** - 比环境变量更安全（推荐）
- 🔑 **环境变量模式** - 兼容传统部署
- 🧹 **内存安全清除** - 使用后自动覆盖敏感数据
- 📊 **审计日志** - 完整的密钥访问记录
- 🔄 **密钥轮换** - 无需重启服务
- ⚠️ **危险变量检测** - 自动识别 RCE 风险

## 快速开始

### 安装

```bash
pip install doppler-ssh-skill
```

### 配置 Doppler

```bash
# 1. 安装 Doppler CLI
# macOS/Linux
curl -Ls https://cli.doppler.com/install.sh | sh

# 2. 登录
doppler login

# 3. 创建项目
doppler projects create ssh-mcp-server
doppler configs create prod

# 4. 添加 secrets
doppler secrets set SSHMCP_HOST_PROD_PASSWORD="your-password" --config prod
doppler secrets set SSHMCP_HOST_PROD_KEY_PASSPHRASE="key-passphrase" --config prod

# 5. 生成 Service Token
doppler configs tokens create prod-token --config prod --plain
```

### 使用

```python
from doppler_ssh import DopplerSSHSkill, DopplerMode

# 创建实例（文件挂载模式 - 推荐）
skill = DopplerSSHSkill(
    project="ssh-mcp-server",
    config="prod",
    mode=DopplerMode.MOUNT
)

# 加载主机配置
with skill:
    host_config = skill.load_host_config("prod")
    print(host_config.password)
    
    # 使用后安全清除
    skill.secure_clear(host_config)
```

### CLI 使用

```bash
# 验证配置
doppler-ssh-skill validate --config config.yaml

# 加载主机配置
doppler-ssh-skill load -p ssh-mcp-server -c prod --host prod-db

# 生成模板
doppler-ssh-skill template -p ssh-mcp-server -c prod -o secrets.tmpl

# 列出 secrets
doppler-ssh-skill list-secrets -p ssh-mcp-server
```

## 配置文件

```yaml
# config.yaml
doppler:
  enabled: true
  mode: mount  # mount | env
  project: ssh-mcp-server
  config: prod
  mount_path: /run/secrets/ssh
  mount_max_reads: 1

hosts:
  prod:
    host: "192.168.1.100"
    port: 22
    username: "root"
    auth_source: "doppler"
    secret_prefix: "prod"
    auth_type: "password"
```

## 安全特性

### 1. Service Token（生产环境必需）

```bash
# 生成 Service Token（只读）
doppler configs tokens create prod-token --config prod --plain

# 设置环境变量
export DOPPLER_TOKEN="dp.st.xxx"
```

### 2. 文件挂载模式（最安全）

```bash
# 使用 --mount 代替环境变量
doppler run \
  --mount /run/secrets/ssh \
  --mount-max-reads 1 \
  -- ./ssh-mcp-server
```

### 3. 内存安全清除

```python
# 自动清除内存中的 secrets
skill.secure_clear(host_config)
```

### 4. 危险变量检测

自动检测并拒绝以下危险变量名：
- `LD_PRELOAD`, `LD_LIBRARY_PATH` - Linux RCE
- `DYLD_INSERT_LIBRARIES` - macOS RCE
- `PYTHONWARNINGS`, `NODE_OPTIONS` - 语言级

## 架构

```
┌─────────────────────────────────────────┐
│         Doppler SSH Skill               │
├─────────────────────────────────────────┤
│  ┌─────────┐    ┌─────────────────┐    │
│  │  Mount  │    │   Environment   │    │
│  │  Mode   │ or │     Mode        │    │
│  └────┬────┘    └────────┬────────┘    │
│       │                  │             │
│       ▼                  ▼             │
│  ┌─────────────────────────────────┐   │
│  │      SecretResolver             │   │
│  │  - normalize_host_name()        │   │
│  │  - build_secret_name()          │   │
│  └─────────────────────────────────┘   │
│                   │                    │
│                   ▼                    │
│  ┌─────────────────────────────────┐   │
│  │      SecurityManager            │   │
│  │  - validate_token_type()        │   │
│  │  - secure_clear_string()        │   │
│  │  - mask_secrets_in_logs()       │   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘
```

## 开发

```bash
# 克隆仓库
git clone https://github.com/example/doppler-ssh-skill.git
cd doppler-ssh-skill

# 安装依赖
pip install -e ".[dev]"

# 运行测试
pytest

# 代码格式化
black src/
ruff check src/

# 类型检查
mypy src/
```

## 许可证

MIT License - 详见 [LICENSE](LICENSE)

## 参考

- [Doppler 官方文档](https://docs.doppler.com)
- [Doppler CLI 指南](https://docs.doppler.com/docs/cli)
- [Doppler Service Tokens](https://docs.doppler.com/docs/service-tokens)
