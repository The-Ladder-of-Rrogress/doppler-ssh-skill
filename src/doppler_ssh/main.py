"""Main Doppler SSH Skill class."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from doppler_ssh.core.cache import SecretCache
from doppler_ssh.core.config import DopplerConfig, DopplerMode, HostConfig
from doppler_ssh.core.resolver import SecretResolver
from doppler_ssh.core.security import SecurityManager, SecurityError, SecurityWarning
from doppler_ssh.doppler.client import DopplerClient
from doppler_ssh.doppler.mounter import DopplerMounter


class DopplerSSHSkill:
    """
    Doppler SSH MCP Server 密钥管理 Skill v2.0.
    
    为 SSH MCP Server 提供企业级密钥管理，支持：
    - Service Token 认证（生产环境推荐）
    - 文件挂载模式（最安全，推荐）
    - 环境变量注入模式
    - 内存安全清除
    - 审计日志
    
    示例:
        >>> skill = DopplerSSHSkill(
        ...     project="ssh-mcp-server",
        ...     config="prod",
        ...     mode=DopplerMode.MOUNT
        ... )
        >>> host_config = skill.load_host_config("prod-db")
        >>> print(host_config.password)
        'secret123'
    """
    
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
    ):
        """
        初始化 Doppler SSH Skill.
        
        Args:
            project: Doppler 项目名称
            config: Doppler 配置名称 (dev/staging/prod)
            mode: 运行模式，默认 MOUNT（文件挂载）
            mount_path: 挂载点路径（仅 mount 模式）
            mount_max_reads: 挂载文件最大读取次数
            service_token: Doppler Service Token
            api_host: Doppler API 地址
            timeout: API 请求超时
            cache_ttl: Secret 缓存时间（秒）
            logger: 可选的日志记录器
        """
        self.project = project
        self.config = config
        self.mode = mode
        self.mount_path = mount_path or "/run/secrets/ssh"
        self.mount_max_reads = mount_max_reads
        self.service_token = service_token or os.getenv("DOPPLER_TOKEN")
        self.api_host = api_host
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        
        self.logger = logger or logging.getLogger(__name__)
        self.security = SecurityManager(self.logger)
        self.resolver = SecretResolver()
        
        # 验证 token
        self._validate_token()
        
        # 初始化组件
        self._init_components()
    
    def _validate_token(self) -> None:
        """验证 Token 类型."""
        if not self.service_token:
            raise ValueError(
                "Doppler Service Token is required. "
                "Provide it as an argument or set DOPPLER_TOKEN environment variable."
            )
        
        try:
            token_type = self.security.validate_token_type(self.service_token)
            self.logger.info(f"Using Doppler {token_type}")
        except SecurityWarning as e:
            self.logger.warning(str(e))
    
    def _init_components(self) -> None:
        """初始化内部组件."""
        # 缓存
        self.cache = SecretCache[str](
            ttl=self.cache_ttl,
            max_reads=self.mount_max_reads
        )
        
        # Doppler 客户端
        self.client = DopplerClient(
            token=self.service_token,
            api_host=self.api_host,
            timeout=self.timeout,
            project=self.project,
            config=self.config
        )
        
        # 挂载管理器（仅 mount 模式）
        if self.mode == DopplerMode.MOUNT:
            self.mounter = DopplerMounter(
                mount_path=self.mount_path,
                max_reads=self.mount_max_reads
            )
        else:
            self.mounter = None
    
    @classmethod
    def from_config(
        cls,
        config_path: Union[str, Path],
        **overrides
    ) -> "DopplerSSHSkill":
        """
        从配置文件创建实例.
        
        Args:
            config_path: 配置文件路径
            **overrides: 覆盖配置文件的参数
            
        Returns:
            DopplerSSHSkill 实例
        """
        doppler_cfg = DopplerConfig.from_yaml(config_path)
        
        # 应用覆盖
        config_dict = doppler_cfg.to_dict()
        config_dict.update(overrides)
        
        return cls(
            project=config_dict.get("project", ""),
            config=config_dict.get("config", "dev"),
            mode=DopplerMode(config_dict.get("mode", "mount")),
            mount_path=config_dict.get("mount_path"),
            mount_max_reads=config_dict.get("mount_max_reads", 1),
            api_host=config_dict.get("api_host"),
            timeout=config_dict.get("timeout", 30),
            cache_ttl=config_dict.get("cache_ttl", 300)
        )
    
    def load_host_config(self, host_name: str) -> HostConfig:
        """
        加载主机配置，自动注入 Doppler secrets.
        
        根据 mode 选择注入方式:
        - MOUNT: 从挂载的文件读取（更安全）
        - ENV: 从环境变量读取
        
        Args:
            host_name: 主机名
            
        Returns:
            包含 secrets 的主机配置
        """
        if self.mode == DopplerMode.MOUNT:
            return self._load_from_mount(host_name)
        else:
            return self._load_from_env(host_name)
    
    def _load_from_mount(self, host_name: str) -> HostConfig:
        """从挂载的文件加载 secrets."""
        secrets = self.mounter.read_all_secrets(host_name)
        
        host_config = HostConfig(
            name=host_name,
            host="",  # 从其他配置获取
            auth_source="doppler",
            mount_name=host_name
        )
        
        # 注入 secrets
        if "password" in secrets:
            host_config.password = secrets["password"]
            self.security.log_access(host_name, "password")
        
        if "key_passphrase" in secrets:
            host_config.key_passphrase = secrets["key_passphrase"]
            self.security.log_access(host_name, "key_passphrase")
        
        if "sudo_password" in secrets:
            host_config.sudo_password = secrets["sudo_password"]
            self.security.log_access(host_name, "sudo_password")
        
        if "ssh_key" in secrets:
            host_config.ssh_key = secrets["ssh_key"]
            self.security.log_access(host_name, "ssh_key")
        
        return host_config
    
    def _load_from_env(self, host_name: str) -> HostConfig:
        """从环境变量加载 secrets."""
        secret_names = self.resolver.get_all_secret_names(host_name)
        
        host_config = HostConfig(
            name=host_name,
            host="",
            auth_source="doppler",
            secret_prefix=host_name
        )
        
        # 尝试从缓存获取
        secrets = {}
        for secret_type, env_name in secret_names.items():
            # 先检查缓存
            cached = self.cache.get(env_name)
            if cached:
                secrets[secret_type] = cached
                continue
            
            # 从环境变量获取
            value = os.getenv(env_name)
            if value:
                secrets[secret_type] = value
                self.cache.set(env_name, value)
                self.security.log_access(host_name, secret_type)
        
        # 注入到配置
        if "password" in secrets:
            host_config.password = secrets["password"]
        if "key_passphrase" in secrets:
            host_config.key_passphrase = secrets["key_passphrase"]
        if "sudo_password" in secrets:
            host_config.sudo_password = secrets["sudo_password"]
        if "ssh_key" in secrets:
            host_config.ssh_key = secrets["ssh_key"]
        
        return host_config
    
    def load_all_hosts(self, host_configs: Dict[str, Dict[str, Any]]) -> Dict[str, HostConfig]:
        """
        加载所有主机配置.
        
        Args:
            host_configs: {host_name: config_dict} 字典
            
        Returns:
            {host_name: HostConfig} 字典
        """
        result = {}
        
        for host_name, config_dict in host_configs.items():
            host_config = self.load_host_config(host_name)
            
            # 合并基础配置
            for key, value in config_dict.items():
                if hasattr(host_config, key) and getattr(host_config, key) is None:
                    setattr(host_config, key, value)
            
            result[host_name] = host_config
        
        return result
    
    def secure_clear(self, host_config: HostConfig) -> None:
        """
        安全清除主机配置中的 secrets.
        
        Args:
            host_config: 主机配置
        """
        host_config.clear_secrets()
    
    def generate_mount_template(self, host_name: str) -> str:
        """
        生成 Doppler 挂载模板.
        
        Args:
            host_name: 主机名
            
        Returns:
            模板内容
        """
        normalized = self.resolver.normalize_name(host_name)
        
        template = f"""# SSH MCP Server Secrets for {host_name}
PASSWORD={{{{.SSHMCP_HOST_{normalized}_PASSWORD}}}}
KEY_PASSPHRASE={{{{.SSHMCP_HOST_{normalized}_KEY_PASSPHRASE}}}}
SUDO_PASSWORD={{{{.SSHMCP_HOST_{normalized}_SUDO_PASSWORD}}}}
SSH_KEY={{{{.SSHMCP_HOST_{normalized}_SSH_KEY}}}}
"""
        return template
    
    def validate_setup(self) -> Dict[str, Any]:
        """
        验证 Doppler 配置是否正确.
        
        Returns:
            验证结果字典
        """
        result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "info": {}
        }
        
        # 检查 token
        if not self.service_token:
            result["valid"] = False
            result["errors"].append("DOPPLER_TOKEN not set")
        elif self.service_token.startswith("dp.pt."):
            result["warnings"].append(
                "Using Personal Token. Consider using Service Token for production."
            )
        
        # 检查项目配置
        if not self.project:
            result["valid"] = False
            result["errors"].append("Project name not configured")
        
        # 尝试连接 Doppler
        try:
            projects = self.client.list_projects()
            result["info"]["projects_count"] = len(projects)
            
            # 检查项目是否存在
            project_names = [p.get("name") for p in projects]
            if self.project not in project_names:
                result["warnings"].append(
                    f"Project '{self.project}' not found in accessible projects"
                )
        except Exception as e:
            result["valid"] = False
            result["errors"].append(f"Failed to connect to Doppler: {e}")
        
        return result
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息."""
        return self.cache.stats()
    
    def clear_cache(self) -> int:
        """清除缓存."""
        return self.cache.clear_secrets(self.security)
    
    def close(self) -> None:
        """清理资源."""
        self.clear_cache()
        self.client.close()
    
    def __enter__(self) -> "DopplerSSHSkill":
        """上下文管理器入口."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器退出."""
        self.close()
