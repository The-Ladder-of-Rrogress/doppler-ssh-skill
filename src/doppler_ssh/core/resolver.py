"""Secret name resolver for Doppler SSH Skill."""

from __future__ import annotations

import re
from typing import Tuple


class SecretResolver:
    """
    Secret 名称解析器.
    
    负责主机名规范化、Secret 名称构建和解析.
    
    命名规范:
    - 主机名: prod-db-01 → PROD_DB_01
    - Secret: SSHMCP_HOST_PROD_DB_PASSWORD
    
    示例:
        >>> resolver = SecretResolver()
        >>> resolver.normalize_name("prod-db-01")
        'PROD_DB_01'
        >>> resolver.build_secret_name("prod-db", "password")
        'SSHMCP_HOST_PROD_DB_PASSWORD'
    """
    
    # Secret 名称前缀
    PREFIX = "SSHMCP_HOST"
    
    # 支持的 Secret 类型
    SECRET_TYPES = {
        "password": "PASSWORD",
        "key_passphrase": "KEY_PASSPHRASE",
        "sudo_password": "SUDO_PASSWORD",
        "ssh_key": "SSH_KEY",
    }
    
    def __init__(self):
        """初始化解析器."""
        pass
    
    @staticmethod
    def normalize_name(name: str) -> str:
        """
        将主机名转换为环境变量安全格式.
        
        规则:
        1. 转换为大写
        2. 非字母数字字符替换为下划线
        3. 连续下划线合并
        4. 去除首尾下划线
        
        Args:
            name: 原始主机名
            
        Returns:
            规范化后的主机名
            
        示例:
            >>> SecretResolver.normalize_name("prod-db-01")
            'PROD_DB_01'
            >>> SecretResolver.normalize_name("web.server")
            'WEB_SERVER'
            >>> SecretResolver.normalize_name("my-host_01")
            'MY_HOST_01'
            >>> SecretResolver.normalize_name("192.168.1.1")
            '192_168_1_1'
        """
        # 转换为大写
        normalized = name.upper()
        
        # 非字母数字字符替换为下划线
        normalized = re.sub(r'[^A-Z0-9]', '_', normalized)
        
        # 合并连续下划线
        normalized = re.sub(r'_+', '_', normalized)
        
        # 去除首尾下划线
        normalized = normalized.strip('_')
        
        return normalized
    
    def build_secret_name(self, host_name: str, secret_type: str) -> str:
        """
        构建 Doppler secret 名称.
        
        格式: SSHMCP_HOST_{NORMALIZED_HOST}_{TYPE}
        
        Args:
            host_name: 主机名
            secret_type: Secret 类型 (password/key_passphrase/sudo_password/ssh_key)
            
        Returns:
            完整的 Secret 名称
            
        Raises:
            ValueError: 如果 secret_type 不支持
            
        示例:
            >>> resolver = SecretResolver()
            >>> resolver.build_secret_name("prod-db", "password")
            'SSHMCP_HOST_PROD_DB_PASSWORD'
            >>> resolver.build_secret_name("web.server", "key_passphrase")
            'SSHMCP_HOST_WEB_SERVER_KEY_PASSPHRASE'
        """
        normalized = self.normalize_name(host_name)
        
        # 验证 secret_type
        if secret_type not in self.SECRET_TYPES:
            raise ValueError(
                f"Unsupported secret type: {secret_type}. "
                f"Supported types: {list(self.SECRET_TYPES.keys())}"
            )
        
        type_upper = self.SECRET_TYPES[secret_type]
        
        return f"{self.PREFIX}_{normalized}_{type_upper}"
    
    def parse_secret_name(self, secret_name: str) -> Tuple[str, str]:
        """
        解析 secret 名称，提取主机名和类型.
        
        Args:
            secret_name: 完整的 Secret 名称
            
        Returns:
            (host_name, secret_type) 元组
            
        Raises:
            ValueError: 如果格式不正确
            
        示例:
            >>> resolver = SecretResolver()
            >>> resolver.parse_secret_name("SSHMCP_HOST_PROD_DB_PASSWORD")
            ('prod-db', 'password')
            >>> resolver.parse_secret_name("SSHMCP_HOST_WEB_SERVER_KEY_PASSPHRASE")
            ('web-server', 'key_passphrase')
        """
        pattern = rf'^{self.PREFIX}_(.+)_(PASSWORD|KEY_PASSPHRASE|SUDO_PASSWORD|SSH_KEY)$'
        match = re.match(pattern, secret_name)
        
        if not match:
            raise ValueError(
                f"Invalid secret name format: {secret_name}. "
                f"Expected format: {self.PREFIX}_{{HOST}}_{{TYPE}}"
            )
        
        host_part = match.group(1).lower().replace('_', '-')
        type_upper = match.group(2)
        
        # 反向查找 secret_type
        secret_type = None
        for key, value in self.SECRET_TYPES.items():
            if value == type_upper:
                secret_type = key
                break
        
        if secret_type is None:
            raise ValueError(f"Unknown secret type: {type_upper}")
        
        return host_part, secret_type
    
    def get_all_secret_names(self, host_name: str) -> dict[str, str]:
        """
        获取主机的所有 secret 名称.
        
        Args:
            host_name: 主机名
            
        Returns:
            {secret_type: secret_name} 字典
            
        示例:
            >>> resolver = SecretResolver()
            >>> resolver.get_all_secret_names("prod-db")
            {
                'password': 'SSHMCP_HOST_PROD_DB_PASSWORD',
                'key_passphrase': 'SSHMCP_HOST_PROD_DB_KEY_PASSPHRASE',
                'sudo_password': 'SSHMCP_HOST_PROD_DB_SUDO_PASSWORD',
                'ssh_key': 'SSHMCP_HOST_PROD_DB_SSH_KEY'
            }
        """
        return {
            secret_type: self.build_secret_name(host_name, secret_type)
            for secret_type in self.SECRET_TYPES.keys()
        }
    
    def is_valid_secret_name(self, secret_name: str) -> bool:
        """
        检查是否为有效的 secret 名称.
        
        Args:
            secret_name: 要检查的 Secret 名称
            
        Returns:
            是否有效
        """
        try:
            self.parse_secret_name(secret_name)
            return True
        except ValueError:
            return False
    
    def extract_host_from_name(self, secret_name: str) -> str:
        """
        从 secret 名称中提取主机名.
        
        Args:
            secret_name: 完整的 Secret 名称
            
        Returns:
            主机名
            
        示例:
            >>> resolver = SecretResolver()
            >>> resolver.extract_host_from_name("SSHMCP_HOST_PROD_DB_PASSWORD")
            'prod-db'
        """
        host, _ = self.parse_secret_name(secret_name)
        return host
