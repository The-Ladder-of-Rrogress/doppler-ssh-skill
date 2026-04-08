"""In-memory cache for Doppler secrets."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, Generic, Optional, TypeVar

T = TypeVar('T')


@dataclass
class CacheEntry(Generic[T]):
    """缓存条目."""
    
    value: T
    """缓存值."""
    
    expires_at: float
    """过期时间戳."""
    
    access_count: int = field(default=0)
    """访问次数."""
    
    last_accessed: float = field(default_factory=time.time)
    """最后访问时间."""


class SecretCache(Generic[T]):
    """
    Secret 内存缓存.
    
    提供 TTL（生存时间）机制的内存缓存，用于减少 Doppler API 调用.
    
    安全特性:
    - 支持最大读取次数限制（类似 --mount-max-reads）
    - 过期后自动清除
    - 支持手动清除所有敏感数据
    
    示例:
        >>> cache = SecretCache[str](ttl=300)  # 5 分钟 TTL
        >>> cache.set("password", "secret123")
        >>> cache.get("password")
        'secret123'
        >>> time.sleep(300)
        >>> cache.get("password")  # 已过期
        None
    """
    
    def __init__(
        self,
        ttl: int = 300,
        max_reads: Optional[int] = None,
        cleanup_interval: int = 60
    ):
        """
        初始化缓存.
        
        Args:
            ttl: 缓存生存时间（秒），默认 300 秒（5 分钟）
            max_reads: 最大读取次数，None 表示无限制
            cleanup_interval: 清理间隔（秒），用于惰性清理
        """
        self.ttl = ttl
        self.max_reads = max_reads
        self.cleanup_interval = cleanup_interval
        
        self._cache: Dict[str, CacheEntry[T]] = {}
        self._last_cleanup = time.time()
    
    def _should_cleanup(self) -> bool:
        """检查是否需要清理过期条目."""
        return time.time() - self._last_cleanup > self.cleanup_interval
    
    def _cleanup_expired(self) -> int:
        """
        清理过期条目.
        
        Returns:
            清理的条目数量
        """
        now = time.time()
        expired_keys = [
            key for key, entry in self._cache.items()
            if entry.expires_at < now
        ]
        
        for key in expired_keys:
            del self._cache[key]
        
        self._last_cleanup = now
        return len(expired_keys)
    
    def get(self, key: str) -> Optional[T]:
        """
        获取缓存值.
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在或已过期则返回 None
        """
        # 惰性清理
        if self._should_cleanup():
            self._cleanup_expired()
        
        entry = self._cache.get(key)
        
        if entry is None:
            return None
        
        # 检查是否过期
        if entry.expires_at < time.time():
            del self._cache[key]
            return None
        
        # 检查最大读取次数
        if self.max_reads is not None and entry.access_count >= self.max_reads:
            del self._cache[key]
            return None
        
        # 更新访问统计
        entry.access_count += 1
        entry.last_accessed = time.time()
        
        return entry.value
    
    def set(
        self,
        key: str,
        value: T,
        ttl: Optional[int] = None
    ) -> None:
        """
        设置缓存值.
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 可选的自定义 TTL，默认使用实例 TTL
        """
        effective_ttl = ttl if ttl is not None else self.ttl
        expires_at = time.time() + effective_ttl
        
        self._cache[key] = CacheEntry(
            value=value,
            expires_at=expires_at,
            access_count=0,
            last_accessed=time.time()
        )
    
    def delete(self, key: str) -> bool:
        """
        删除缓存条目.
        
        Args:
            key: 缓存键
            
        Returns:
            是否成功删除
        """
        if key in self._cache:
            del self._cache[key]
            return True
        return False
    
    def clear(self) -> int:
        """
        清除所有缓存.
        
        Returns:
            清除的条目数量
        """
        count = len(self._cache)
        self._cache.clear()
        return count
    
    def clear_secrets(self, security_manager=None) -> int:
        """
        安全清除所有 secrets（覆盖内存）.
        
        Args:
            security_manager: 可选的安全管理器，用于安全清除
            
        Returns:
            清除的条目数量
        """
        count = 0
        
        for key, entry in list(self._cache.items()):
            # 如果是字符串，尝试安全清除
            if isinstance(entry.value, str) and security_manager:
                security_manager.secure_clear_string(entry.value)
            
            del self._cache[key]
            count += 1
        
        return count
    
    def has(self, key: str) -> bool:
        """
        检查键是否存在且未过期.
        
        Args:
            key: 缓存键
            
        Returns:
            是否存在
        """
        entry = self._cache.get(key)
        
        if entry is None:
            return False
        
        if entry.expires_at < time.time():
            del self._cache[key]
            return False
        
        return True
    
    def keys(self) -> list[str]:
        """
        获取所有有效的缓存键.
        
        Returns:
            缓存键列表
        """
        # 清理过期条目
        self._cleanup_expired()
        
        return list(self._cache.keys())
    
    def stats(self) -> dict:
        """
        获取缓存统计信息.
        
        Returns:
            统计信息字典
        """
        now = time.time()
        
        total = len(self._cache)
        expired = sum(1 for e in self._cache.values() if e.expires_at < now)
        active = total - expired
        
        total_accesses = sum(e.access_count for e in self._cache.values())
        
        return {
            "total_entries": total,
            "active_entries": active,
            "expired_entries": expired,
            "total_accesses": total_accesses,
            "ttl_seconds": self.ttl,
            "max_reads": self.max_reads,
        }
    
    def get_ttl_remaining(self, key: str) -> Optional[float]:
        """
        获取剩余 TTL.
        
        Args:
            key: 缓存键
            
        Returns:
            剩余秒数，如果不存在则返回 None
        """
        entry = self._cache.get(key)
        
        if entry is None:
            return None
        
        remaining = entry.expires_at - time.time()
        return max(0, remaining)
    
    def __len__(self) -> int:
        """返回缓存条目数量."""
        return len(self._cache)
    
    def __contains__(self, key: str) -> bool:
        """检查键是否存在."""
        return self.has(key)
