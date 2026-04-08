"""
Doppler SSH Skill - 企业级 SSH 密钥管理方案

为 SSH MCP Server 提供安全的密钥管理，支持：
- Service Token 认证
- 文件挂载模式（推荐）
- 环境变量注入模式
- 内存安全清除
- 审计日志

示例:
    >>> from doppler_ssh import DopplerSSHSkill
    >>> skill = DopplerSSHSkill(
    ...     project="ssh-mcp-server",
    ...     config="prod",
    ...     mode=DopplerMode.MOUNT
    ... )
    >>> host_config = skill.load_host_config("prod-db")
    >>> print(host_config["password"])
"""

from doppler_ssh.core.config import DopplerConfig, HostConfig
from doppler_ssh.core.resolver import SecretResolver
from doppler_ssh.core.security import SecurityManager, SecurityError, SecurityWarning
from doppler_ssh.core.cache import SecretCache
from doppler_ssh.doppler.client import DopplerClient
from doppler_ssh.doppler.mounter import DopplerMounter
from doppler_ssh.main import DopplerSSHSkill, DopplerMode

__version__ = "2.0.0"
__author__ = "SSH MCP Team"

__all__ = [
    # 主类
    "DopplerSSHSkill",
    "DopplerMode",
    # 配置
    "DopplerConfig",
    "HostConfig",
    # 核心组件
    "SecretResolver",
    "SecurityManager",
    "SecurityError",
    "SecurityWarning",
    "SecretCache",
    # Doppler 组件
    "DopplerClient",
    "DopplerMounter",
]
