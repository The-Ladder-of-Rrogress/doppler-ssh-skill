"""Configuration management for Doppler SSH Skill."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Union

import os

import yaml


class DopplerMode(Enum):
    """Doppler 运行模式."""

    ENV = "env"
    """环境变量注入模式."""

    MOUNT = "mount"
    """文件挂载模式（推荐，更安全）."""


@dataclass
class DopplerConfig:
    """Doppler 配置."""

    enabled: bool = True
    """是否启用 Doppler."""

    mode: DopplerMode = DopplerMode.MOUNT
    """运行模式，默认使用挂载模式."""

    project: str = ""
    """Doppler 项目名称."""

    config: str = "dev"
    """Doppler 配置名称 (dev/staging/prod)."""

    mount_path: str = "/run/secrets/ssh"
    """挂载点路径（仅 mount 模式使用）."""

    mount_max_reads: int = 1
    """挂载文件最大读取次数，默认 1 次."""

    service_token: Optional[str] = None
    """Doppler Service Token，如未提供则从环境变量 DOPPLER_TOKEN 读取."""

    api_host: str = "https://api.doppler.com"
    """Doppler API 地址."""

    timeout: int = 30
    """API 请求超时时间（秒）."""

    cache_ttl: int = 300
    """Secret 缓存时间（秒），默认 5 分钟."""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DopplerConfig":
        """从字典创建配置."""
        # 处理 mode 枚举
        if "mode" in data and isinstance(data["mode"], str):
            data["mode"] = DopplerMode(data["mode"])

        # 过滤掉未知的字段
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in known_fields}

        return cls(**filtered_data)

    @classmethod
    def from_yaml(cls, path: Union[str, Path]) -> "DopplerConfig":
        """从 YAML 文件加载配置."""
        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        # 提取 doppler 配置部分
        doppler_data = data.get("doppler", {})

        return cls.from_dict(doppler_data)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典."""
        return {
            "enabled": self.enabled,
            "mode": self.mode.value,
            "project": self.project,
            "config": self.config,
            "mount_path": self.mount_path,
            "mount_max_reads": self.mount_max_reads,
            "api_host": self.api_host,
            "timeout": self.timeout,
            "cache_ttl": self.cache_ttl,
            # 注意: service_token 不包含在字典中（安全）
        }

    def validate(self) -> None:
        """
        Validate the configuration.

        Checks that required fields are set based on the mode of operation.
        For MOUNT mode, validates mount_path and mount_max_reads.
        Always validates that a service token is available.

        Raises:
            ValueError: If required configuration is missing.
        """
        if not self.enabled:
            return

        if not self.project:
            raise ValueError("Doppler project name is required")

        if self.mode == DopplerMode.MOUNT:
            if not self.mount_path:
                raise ValueError("Mount path is required for mount mode")
            if self.mount_max_reads < 1:
                raise ValueError("Mount max reads must be at least 1")

        token = self.service_token or os.getenv("DOPPLER_TOKEN")
        if not token:
            raise ValueError(
                "Doppler Service Token is required. "
                "Set it in config or via DOPPLER_TOKEN environment variable."
            )


@dataclass
class HostConfig:
    """SSH 主机配置."""

    name: str
    """主机名称."""

    host: str
    """主机地址."""

    port: int = 22
    """SSH 端口."""

    username: str = ""
    """用户名."""

    auth_type: str = "password"
    """认证类型: password | private_key."""

    auth_source: str = "doppler"
    """认证来源: doppler | config | env."""

    secret_prefix: str = ""
    """Secret 名称前缀，默认使用主机名."""

    mount_name: str = ""
    """挂载子目录名（仅 mount 模式）."""

    private_key_path: Optional[str] = None
    """私钥路径（仅 private_key 认证）."""

    description: Optional[str] = None
    """主机描述."""

    # 运行时注入的 secrets（不序列化）
    _password: Optional[str] = field(default=None, repr=False)
    _key_passphrase: Optional[str] = field(default=None, repr=False)
    _sudo_password: Optional[str] = field(default=None, repr=False)
    _ssh_key: Optional[str] = field(default=None, repr=False)

    def __post_init__(self):
        """初始化后处理."""
        if not self.secret_prefix:
            self.secret_prefix = self.name
        if not self.mount_name:
            self.mount_name = self.name

    @property
    def password(self) -> Optional[str]:
        """获取密码."""
        return self._password

    @password.setter
    def password(self, value: Optional[str]) -> None:
        """设置密码."""
        self._password = value

    @property
    def key_passphrase(self) -> Optional[str]:
        """获取密钥密码."""
        return self._key_passphrase

    @key_passphrase.setter
    def key_passphrase(self, value: Optional[str]) -> None:
        """设置密钥密码."""
        self._key_passphrase = value

    @property
    def sudo_password(self) -> Optional[str]:
        """获取 sudo 密码."""
        return self._sudo_password

    @sudo_password.setter
    def sudo_password(self, value: Optional[str]) -> None:
        """设置 sudo 密码."""
        self._sudo_password = value

    @property
    def ssh_key(self) -> Optional[str]:
        """获取 SSH 私钥."""
        return self._ssh_key

    @ssh_key.setter
    def ssh_key(self, value: Optional[str]) -> None:
        """设置 SSH 私钥."""
        self._ssh_key = value

    def clear_secrets(self) -> None:
        """清除所有 secrets（内存安全）."""
        self._password = None
        self._key_passphrase = None
        self._sudo_password = None
        self._ssh_key = None

    def has_auth_configured(self) -> bool:
        """检查是否配置了认证信息."""
        if self.auth_type == "password":
            return self._password is not None
        elif self.auth_type == "private_key":
            return self.private_key_path is not None
        return False

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "HostConfig":
        """从字典创建主机配置."""
        # 提取已知字段
        known_fields = {
            "host",
            "port",
            "username",
            "auth_type",
            "auth_source",
            "secret_prefix",
            "mount_name",
            "private_key_path",
            "description",
        }

        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        filtered_data["name"] = name

        return cls(**filtered_data)

    def to_dict(self, include_secrets: bool = False) -> Dict[str, Any]:
        """
        转换为字典.

        Args:
            include_secrets: 是否包含 secrets（默认 False，安全）
        """
        result = {
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "auth_type": self.auth_type,
            "auth_source": self.auth_source,
            "secret_prefix": self.secret_prefix,
            "mount_name": self.mount_name,
            "private_key_path": self.private_key_path,
            "description": self.description,
        }

        if include_secrets:
            result["password"] = self._password
            result["key_passphrase"] = self._key_passphrase
            result["sudo_password"] = self._sudo_password
            result["ssh_key"] = self._ssh_key

        return result
