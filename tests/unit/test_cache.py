"""Tests for core/cache.py - SecretCache."""

from __future__ import annotations

import time

import pytest

from doppler_ssh.core.cache import CacheEntry, SecretCache


class TestCacheEntry:
    """Tests for CacheEntry dataclass."""

    def test_cache_entry_creation(self):
        """Test CacheEntry creation."""
        entry = CacheEntry(
            value="test-value",
            expires_at=time.time() + 300,
        )

        assert entry.value == "test-value"
        assert entry.expires_at > time.time()
        assert entry.access_count == 0

    def test_cache_entry_with_custom_values(self):
        """Test CacheEntry with custom values."""
        expires_at = time.time() + 600

        entry = CacheEntry(
            value="secret",
            expires_at=expires_at,
            access_count=5,
            last_accessed=time.time(),
        )

        assert entry.value == "secret"
        assert entry.expires_at == expires_at
        assert entry.access_count == 5


class TestSecretCache:
    """Tests for SecretCache class."""

    def test_default_values(self):
        """Test default initialization values."""
        cache = SecretCache()

        assert cache.ttl == 300
        assert cache.max_reads is None
        assert cache.cleanup_interval == 60

    def test_custom_values(self):
        """Test custom initialization values."""
        cache = SecretCache(
            ttl=600,
            max_reads=3,
            cleanup_interval=120,
        )

        assert cache.ttl == 600
        assert cache.max_reads == 3
        assert cache.cleanup_interval == 120

    def test_set_and_get(self):
        """Test set and get operations."""
        cache = SecretCache(ttl=300)

        cache.set("key1", "value1")

        assert cache.get("key1") == "value1"

    def test_get_nonexistent_key(self):
        """Test get returns None for nonexistent key."""
        cache = SecretCache()

        assert cache.get("nonexistent") is None

    def test_get_after_expiration(self):
        """Test get returns None after TTL expires."""
        cache = SecretCache(ttl=1)

        cache.set("key1", "value1")

        time.sleep(1.1)

        assert cache.get("key1") is None

    def test_delete(self):
        """Test delete operation."""
        cache = SecretCache()

        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

        deleted = cache.delete("key1")
        assert deleted is True
        assert cache.get("key1") is None

    def test_delete_nonexistent(self):
        """Test delete returns False for nonexistent key."""
        cache = SecretCache()

        deleted = cache.delete("nonexistent")
        assert deleted is False

    def test_clear(self):
        """Test clear operation."""
        cache = SecretCache()

        cache.set("key1", "value1")
        cache.set("key2", "value2")

        count = cache.clear()

        assert count == 2
        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_clear_empty_cache(self):
        """Test clear on empty cache."""
        cache = SecretCache()

        count = cache.clear()

        assert count == 0

    def test_max_reads_limit(self):
        """Test max reads limit."""
        cache = SecretCache(max_reads=2)

        cache.set("key1", "value1")

        assert cache.get("key1") == "value1"
        assert cache.get("key1") == "value1"
        assert cache.get("key1") is None

    def test_has_method(self):
        """Test has method."""
        cache = SecretCache(ttl=300)

        assert cache.has("key1") is False

        cache.set("key1", "value1")

        assert cache.has("key1") is True

    def test_has_after_expiration(self):
        """Test has returns False after expiration."""
        cache = SecretCache(ttl=1)

        cache.set("key1", "value1")

        time.sleep(1.1)

        assert cache.has("key1") is False

    def test_keys_method(self):
        """Test keys method."""
        cache = SecretCache()

        cache.set("key1", "value1")
        cache.set("key2", "value2")

        keys = cache.keys()

        assert "key1" in keys
        assert "key2" in keys

    def test_keys_after_expiration(self):
        """Test keys method excludes expired entries."""
        cache = SecretCache(ttl=1)

        cache.set("key1", "value1")

        time.sleep(1.1)

        keys = cache.keys()

        assert "key1" not in keys

    def test_stats_method(self):
        """Test stats method."""
        cache = SecretCache(ttl=300, max_reads=2)

        cache.set("key1", "value1")
        cache.get("key1")
        cache.get("key1")

        stats = cache.stats()

        assert stats["total_entries"] >= 0
        assert stats["ttl_seconds"] == 300
        assert stats["max_reads"] == 2

    def test_get_ttl_remaining(self):
        """Test get_ttl_remaining method."""
        cache = SecretCache(ttl=300)

        cache.set("key1", "value1")

        remaining = cache.get_ttl_remaining("key1")

        assert remaining is not None
        assert 0 < remaining <= 300

    def test_get_ttl_remaining_nonexistent(self):
        """Test get_ttl_remaining returns None for nonexistent key."""
        cache = SecretCache()

        remaining = cache.get_ttl_remaining("nonexistent")

        assert remaining is None

    def test_len_method(self):
        """Test __len__ method."""
        cache = SecretCache()

        assert len(cache) == 0

        cache.set("key1", "value1")
        assert len(cache) == 1

        cache.set("key2", "value2")
        assert len(cache) == 2

    def test_contains_method(self):
        """Test __contains__ method."""
        cache = SecretCache()

        assert "key1" not in cache

        cache.set("key1", "value1")

        assert "key1" in cache

    def test_set_with_custom_ttl(self):
        """Test set with custom TTL."""
        cache = SecretCache(ttl=300)

        cache.set("key1", "value1", ttl=600)

        time.sleep(0.5)

        entry = cache._cache["key1"]
        expected_expiry = time.time() + 600

        assert entry.expires_at > expected_expiry - 1

    def test_clear_secrets_with_security_manager(self):
        """Test clear_secrets with security manager."""
        cache = SecretCache()

        cache.set("key1", "secret-value")
        cache.set("key2", "another-secret")

        security_manager = pytest.importorskip("doppler_ssh.core.security").SecurityManager()

        count = cache.clear_secrets(security_manager)

        assert count == 2
        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_cleanup_expired(self):
        """Test internal _cleanup_expired method."""
        cache = SecretCache(ttl=1, cleanup_interval=0)

        cache.set("key1", "value1")

        time.sleep(1.1)

        count = cache._cleanup_expired()

        assert count == 1
        assert "key1" not in cache._cache

    def test_multiple_keys_expiration(self):
        """Test expiration of multiple keys."""
        cache = SecretCache(ttl=1)

        cache.set("key1", "value1")
        cache.set("key2", "value2")

        time.sleep(1.1)

        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_access_count_increments(self):
        """Test access count increments on get."""
        cache = SecretCache(max_reads=5)

        cache.set("key1", "value1")

        cache.get("key1")
        cache.get("key1")

        entry = cache._cache["key1"]

        assert entry.access_count == 2


class TestSecretCacheIntegration:
    """Integration tests for SecretCache."""

    def test_cache_with_generic_type(self):
        """Test cache with generic type."""
        cache: SecretCache[list] = SecretCache()

        cache.set("my-list", [1, 2, 3])

        value = cache.get("my-list")

        assert value == [1, 2, 3]

    def test_cache_ttl_behavior(self):
        """Test full TTL behavior."""
        cache = SecretCache(ttl=2)

        cache.set("key1", "value1")

        assert cache.get("key1") == "value1"

        time.sleep(1)

        assert cache.get("key1") == "value1"

        time.sleep(1.5)

        assert cache.get("key1") is None

    def test_cache_concurrent_access(self):
        """Test cache behavior with repeated access."""
        cache = SecretCache(max_reads=3)

        cache.set("key1", "value1")

        for _ in range(3):
            value = cache.get("key1")
            assert value == "value1"

        assert cache.get("key1") is None
