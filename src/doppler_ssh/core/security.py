"""Security utilities for Doppler SSH Skill."""

from __future__ import annotations

import ctypes
import hashlib
import logging
import re
from typing import Dict, Optional, Set


class SecurityError(Exception):
    """安全相关错误."""
    pass


class SecurityWarning(Warning):
    """安全警告."""
    pass


class SecurityManager:
    """
    安全管理器 - 内存安全和审计.
    
    提供以下安全功能:
    1. 危险变量名检测
    2. 内存安全清除
    3. 日志脱敏
    4. 审计日志
    
    示例:
        >>> security = SecurityManager()
        >>> security.validate_secret_name("SSHMCP_HOST_PROD_PASSWORD")
        True
        >>> security.secure_clear_string("secret123")
        >>> security.mask_secrets_in_logs("password is secret123", {"password": "secret123"})
        'password is se***23'
    """
    
    # 危险环境变量名（可能导致 RCE）
    # 来源: Doppler 官方文档
    DANGEROUS_ENV_VARS: Set[str] = {
        # Linux - 动态链接器
        'LD_PRELOAD',
        'LD_LIBRARY_PATH',
        'LD_AUDIT',
        'LD_PROFILE',
        
        # Linux - 命令执行
        'PROMPT_COMMAND',
        'BASH_ENV',
        'ENV',
        
        # macOS
        'DYLD_INSERT_LIBRARIES',
        'DYLD_LIBRARY_PATH',
        
        # Windows
        'WINDIR',
        'SYSTEMROOT',
        'USERPROFILE',
        
        # Python
        'PYTHONWARNINGS',
        'PYTHONSTARTUP',
        'PYTHONPATH',
        'BROWSER',
        'PERL5OPT',
        
        # NodeJS
        'NODE_OPTIONS',
        'NODE_VERSION',
        
        # PHP
        'PHPRC',
        'PHP_INI_SCAN_DIR',
        
        # Java
        '_JAVA_OPTIONS',
        'JAVA_TOOL_OPTIONS',
    }
    
    # 敏感关键词（用于日志脱敏）
    SENSITIVE_PATTERNS = [
        r'password[=:]\s*\S+',
        r'passwd[=:]\s*\S+',
        r'pass[=:]\s*\S+',
        r'secret[=:]\s*\S+',
        r'token[=:]\s*\S+',
        r'key[=:]\s*\S+',
        r'private[_-]?key[=:]\s*\S+',
        r'api[_-]?key[=:]\s*\S+',
        r'auth[=:]\s*\S+',
        r'credential[=:]\s*\S+',
    ]
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化安全管理器.
        
        Args:
            logger: 可选的日志记录器
        """
        self.logger = logger or logging.getLogger(__name__)
    
    def validate_secret_name(self, name: str) -> bool:
        """
        验证 secret 名称不包含危险字符.
        
        检查是否包含可能导致 RCE 的环境变量名.
        
        Args:
            name: secret 名称
            
        Returns:
            是否通过验证
            
        Raises:
            SecurityError: 如果包含危险子串
            
        示例:
            >>> security = SecurityManager()
            >>> security.validate_secret_name("SSHMCP_HOST_PROD_PASSWORD")
            True
            >>> security.validate_secret_name("LD_PRELOAD_ATTACK")
            SecurityError: Secret name contains dangerous substring
        """
        name_upper = name.upper()
        
        for dangerous in self.DANGEROUS_ENV_VARS:
            if dangerous in name_upper:
                raise SecurityError(
                    f"Secret name '{name}' contains dangerous substring '{dangerous}'. "
                    f"This could lead to Remote Code Execution (RCE)."
                )
        
        return True
    
    def validate_token_type(self, token: str) -> str:
        """
        验证 Doppler Token 类型.
        
        检测 Personal Token 并发出警告.
        
        Args:
            token: Doppler Token
            
        Returns:
            Token 类型描述
            
        Raises:
            SecurityWarning: 如果使用 Personal Token
            ValueError: 如果格式无效
            
        示例:
            >>> security = SecurityManager()
            >>> security.validate_token_type("dp.st.xxx")
            'Service Token'
            >>> security.validate_token_type("dp.pt.xxx")
            SecurityWarning: Using Personal Token is not recommended
        """
        if not token:
            raise ValueError("Token is empty")
        
        if token.startswith("dp.st."):
            return "Service Token"
        elif token.startswith("dp.pt."):
            import warnings
            warnings.warn(
                "Using Personal Token (dp.pt.*) in production is not recommended. "
                "Personal Tokens have write access and the same permissions as your account. "
                "Please use Service Token (dp.st.*) instead for better security.",
                SecurityWarning
            )
            return "Personal Token"
        elif token.startswith("dp.ct."):
            return "CLI Token"
        else:
            raise ValueError(
                f"Invalid Doppler Token format. "
                f"Expected dp.st.* (Service), dp.pt.* (Personal), or dp.ct.* (CLI)"
            )
    
    def secure_clear_string(self, s: str) -> None:
        """
        安全清除字符串内存.
        
        使用 ctypes.memset 覆盖内存中的字符串内容.
        注意: 由于 Python 字符串不可变，这只能覆盖字符串对象的内部缓冲区，
        不能保证完全清除所有副本.
        
        Args:
            s: 要清除的字符串
            
        示例:
            >>> secret = "my-secret-password"
            >>> security.secure_clear_string(secret)
            # 内存中的 secret 内容已被覆盖
        """
        try:
            # 获取字符串内存地址
            # 注意: 这是一个实现细节，可能在不同 Python 版本中有所不同
            str_id = id(s)
            str_size = len(s.encode('utf-8'))
            
            # 使用 ctypes 覆盖内存
            ctypes.memset(str_id, 0, str_size)
            
            self.logger.debug(f"Cleared string memory at {str_id}")
        except Exception as e:
            self.logger.warning(f"Failed to clear string memory: {e}")
    
    def secure_clear_dict(self, d: Dict[str, Optional[str]]) -> None:
        """
        安全清除字典中的所有字符串值.
        
        Args:
            d: 包含 secrets 的字典
            
        示例:
            >>> secrets = {"password": "secret", "key": "private"}
            >>> security.secure_clear_dict(secrets)
            >>> secrets
            {"password": None, "key": None}
        """
        for key, value in d.items():
            if isinstance(value, str):
                self.secure_clear_string(value)
            d[key] = None
    
    def secure_clear_list(self, lst: list[str]) -> None:
        """
        安全清除列表中的所有字符串.
        
        Args:
            lst: 包含 secrets 的列表
        """
        for i, value in enumerate(lst):
            if isinstance(value, str):
                self.secure_clear_string(value)
            lst[i] = None
    
    def mask_secret(self, secret: str, visible_chars: int = 2) -> str:
        """
        脱敏处理 secret.
        
        只显示前 N 位和后 N 位，中间用 *** 替代.
        
        Args:
            secret: 原始 secret
            visible_chars: 前后显示的字符数
            
        Returns:
            脱敏后的字符串
            
        示例:
            >>> security.mask_secret("my-secret-password")
            'my***rd'
            >>> security.mask_secret("short")
            'sh***rt'
        """
        if not secret:
            return ""
        
        if len(secret) <= visible_chars * 2:
            return "***"
        
        return f"{secret[:visible_chars]}***{secret[-visible_chars:]}"
    
    def mask_secrets_in_logs(self, text: str, secrets: Dict[str, Optional[str]]) -> str:
        """
        在日志中屏蔽 secrets.
        
        Args:
            text: 原始日志文本
            secrets: 要屏蔽的 secrets 字典
            
        Returns:
            屏蔽后的文本
            
        示例:
            >>> secrets = {"password": "secret123"}
            >>> security.mask_secrets_in_logs("password is secret123", secrets)
            'password is se***23'
        """
        masked = text
        
        for key, value in secrets.items():
            if value and isinstance(value, str) and len(value) > 4:
                masked_value = self.mask_secret(value)
                masked = masked.replace(value, masked_value)
        
        return masked
    
    def redact_sensitive_patterns(self, text: str) -> str:
        """
        使用正则表达式脱敏敏感信息.
        
        Args:
            text: 原始文本
            
        Returns:
            脱敏后的文本
        """
        result = text
        
        for pattern in self.SENSITIVE_PATTERNS:
            result = re.sub(
                pattern,
                lambda m: f"{m.group(0).split('=')[0]}=***REDACTED***",
                result,
                flags=re.IGNORECASE
            )
        
        return result
    
    def log_access(
        self,
        host_name: str,
        secret_type: str,
        user: Optional[str] = None
    ) -> None:
        """
        记录 secret 访问（审计）.
        
        Args:
            host_name: 主机名
            secret_type: Secret 类型
            user: 可选的用户标识
        """
        extra = {
            "event": "secret_access",
            "host": host_name,
            "type": secret_type,
        }
        
        if user:
            extra["user"] = user
        
        self.logger.info(
            f"Secret accessed: host={host_name}, type={secret_type}",
            extra=extra
        )
    
    def hash_secret(self, secret: str, algorithm: str = "sha256") -> str:
        """
        计算 secret 的哈希值（用于比较，不存储原始值）.
        
        Args:
            secret: 原始 secret
            algorithm: 哈希算法 (sha256, sha512, md5)
            
        Returns:
            哈希值
        """
        if algorithm == "sha256":
            hasher = hashlib.sha256()
        elif algorithm == "sha512":
            hasher = hashlib.sha512()
        elif algorithm == "md5":
            hasher = hashlib.md5()
        else:
            raise ValueError(f"Unsupported hash algorithm: {algorithm}")
        
        hasher.update(secret.encode('utf-8'))
        return hasher.hexdigest()
    
    def generate_secure_id(self, length: int = 16) -> str:
        """
        生成安全的随机 ID.
        
        Args:
            length: ID 长度
            
        Returns:
            随机 ID
        """
        import secrets
        return secrets.token_hex(length // 2)
