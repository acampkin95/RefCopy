#!/usr/bin/env python3
"""
Advanced Cache Manager

Intelligent caching system with TTL, LRU eviction, and performance optimization.
Replaces simple dictionary-based caching with enterprise-grade features.
"""

import time
import hashlib
import logging
import threading
from typing import Any, Optional, Dict, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import OrderedDict
import json

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with metadata"""
    key: str
    value: Any
    created_at: datetime
    last_accessed: datetime
    access_count: int = 0
    ttl_seconds: Optional[int] = None
    size_bytes: int = 0
    
    @property
    def is_expired(self) -> bool:
        """Check if entry has expired"""
        if self.ttl_seconds is None:
            return False
        return (datetime.utcnow() - self.created_at).total_seconds() > self.ttl_seconds
    
    def touch(self) -> None:
        """Update last accessed time and increment count"""
        self.last_accessed = datetime.utcnow()
        self.access_count += 1


@dataclass
class CacheStatistics:
    """Cache performance statistics"""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    size_bytes: int = 0
    entry_count: int = 0
    
    @property
    def hit_rate(self) -> float:
        """Calculate cache hit rate"""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'hits': self.hits,
            'misses': self.misses,
            'evictions': self.evictions,
            'size_bytes': self.size_bytes,
            'entry_count': self.entry_count,
            'hit_rate': self.hit_rate
        }


class AdvancedCacheManager:
    """
    Advanced cache manager with LRU eviction, TTL support, and performance tracking.
    
    Features:
    - LRU (Least Recently Used) eviction policy
    - TTL (Time To Live) support per entry
    - Thread-safe operations
    - Performance statistics
    - Memory usage tracking
    - Configurable size limits
    - Background cleanup thread
    """
    
    def __init__(
        self,
        max_size_mb: int = 100,
        max_entries: int = 10000,
        default_ttl: Optional[int] = 3600,  # 1 hour
        cleanup_interval: int = 300,  # 5 minutes
        enable_compression: bool = False
    ):
        """
        Initialize advanced cache manager.
        
        Args:
            max_size_mb: Maximum cache size in MB
            max_entries: Maximum number of cache entries
            default_ttl: Default TTL for entries in seconds (None = no expiration)
            cleanup_interval: Background cleanup interval in seconds
            enable_compression: Enable compression for large entries
        """
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.max_entries = max_entries
        self.default_ttl = default_ttl
        self.enable_compression = enable_compression
        
        # LRU cache storage
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = threading.RLock()
        
        # Statistics
        self._stats = CacheStatistics()
        
        # Background cleanup
        self._cleanup_thread = None
        self._stop_cleanup = threading.Event()
        
        if cleanup_interval > 0:
            self._start_cleanup_thread(cleanup_interval)
        
        logger.info(f"Advanced cache manager initialized: max_size={max_size_mb}MB, max_entries={max_entries}")
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found/expired
        """
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                self._stats.misses += 1
                return None
            
            if entry.is_expired:
                self._remove_entry(key)
                self._stats.misses += 1
                return None
            
            # Update LRU order and statistics
            entry.touch()
            self._cache.move_to_end(key)
            self._stats.hits += 1
            
            return entry.value
    
    def put(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
        force: bool = False
    ) -> bool:
        """
        Put value in cache.
        
        Args:
            key: Cache key
            value: Value to cache
            ttl_seconds: Custom TTL for this entry
            force: Force overwrite existing entry
            
        Returns:
            True if value was cached successfully
        """
        if ttl_seconds is None:
            ttl_seconds = self.default_ttl
        
        # Calculate size
        try:
            serialized = json.dumps(value, default=str)
            size_bytes = len(serialized.encode('utf-8'))
        except (TypeError, ValueError):
            size_bytes = 0
        
        with self._lock:
            # Check if entry exists and not forcing
            if key in self._cache and not force:
                return False
            
            # Check if we need to evict entries
            self._ensure_space(size_bytes)
            
            # Create cache entry
            now = datetime.utcnow()
            entry = CacheEntry(
                key=key,
                value=value,
                created_at=now,
                last_accessed=now,
                ttl_seconds=ttl_seconds,
                size_bytes=size_bytes
            )
            
            # Add to cache
            self._cache[key] = entry
            self._cache.move_to_end(key)
            
            # Update statistics
            self._update_stats()
            
            return True
    
    def remove(self, key: str) -> bool:
        """
        Remove entry from cache.
        
        Args:
            key: Cache key to remove
            
        Returns:
            True if entry was removed
        """
        with self._lock:
            return self._remove_entry(key)
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self._lock:
            self._cache.clear()
            self._update_stats()
            logger.info("Cache cleared")
    
    def get_statistics(self) -> CacheStatistics:
        """Get cache performance statistics"""
        with self._lock:
            self._update_stats()
            return self._stats
    
    def get_keys(self) -> List[str]:
        """Get all cache keys"""
        with self._lock:
            return list(self._cache.keys())
    
    def get_expired_keys(self) -> List[str]:
        """Get list of expired keys"""
        with self._lock:
            return [key for key, entry in self._cache.items() if entry.is_expired]
    
    def cleanup_expired(self) -> int:
        """Remove expired entries and return count removed"""
        with self._lock:
            expired_keys = self.get_expired_keys()
            for key in expired_keys:
                self._remove_entry(key)
            
            if expired_keys:
                logger.info(f"Cleaned up {len(expired_keys)} expired entries")
            
            return len(expired_keys)
    
    def _remove_entry(self, key: str) -> bool:
        """Remove entry and update statistics"""
        if key not in self._cache:
            return False
        
        del self._cache[key]
        self._update_stats()
        return True
    
    def _ensure_space(self, required_bytes: int) -> None:
        """Ensure enough space for new entry by evicting if necessary"""
        # Check entry count limit
        while len(self._cache) >= self.max_entries:
            self._evict_lru()
        
        # Check size limit
        while self._get_total_size() + required_bytes > self.max_size_bytes:
            if not self._cache:
                break  # Can't evict more
            self._evict_lru()
    
    def _evict_lru(self) -> Optional[str]:
        """Evict least recently used entry"""
        if not self._cache:
            return None
        
        # LRU: first item in OrderedDict
        lru_key, lru_entry = next(iter(self._cache.items()))
        self._remove_entry(lru_key)
        self._stats.evictions += 1
        
        logger.debug(f"Evicted LRU entry: {lru_key}")
        return lru_key
    
    def _get_total_size(self) -> int:
        """Calculate total cache size in bytes"""
        return sum(entry.size_bytes for entry in self._cache.values())
    
    def _update_stats(self) -> None:
        """Update cache statistics"""
        self._stats.size_bytes = self._get_total_size()
        self._stats.entry_count = len(self._cache)
    
    def _start_cleanup_thread(self, interval: int) -> None:
        """Start background cleanup thread"""
        def cleanup_worker():
            while not self._stop_cleanup.wait(interval):
                try:
                    self.cleanup_expired()
                except Exception as e:
                    logger.error(f"Cleanup thread error: {e}")
        
        self._cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
        self._cleanup_thread.start()
        logger.info(f"Started cleanup thread with {interval}s interval")
    
    def stop(self) -> None:
        """Stop cache manager and cleanup thread"""
        if self._cleanup_thread:
            self._stop_cleanup.set()
            self._cleanup_thread.join(timeout=5)
            logger.info("Stopped cleanup thread")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.stop()


class PassCacheManager:
    """
    Specialized cache manager for pipeline pass results.
    
    Provides intelligent caching for NLP pipeline passes with
    dependency tracking and selective invalidation.
    """
    
    def __init__(self, base_cache: AdvancedCacheManager):
        """
        Initialize pass cache manager.
        
        Args:
            base_cache: Base cache manager to use
        """
        self.base_cache = base_cache
        self._pass_dependencies: Dict[str, List[str]] = {}
        
    def cache_pass_result(
        self,
        pass_name: str,
        input_hash: str,
        result: Dict[str, Any],
        dependencies: Optional[List[str]] = None
    ) -> None:
        """
        Cache pass result with dependency tracking.
        
        Args:
            pass_name: Name of the pass
            input_hash: Hash of input data
            result: Pass result data
            dependencies: List of dependency pass names
        """
        cache_key = f"pass:{pass_name}:{input_hash}"
        
        # Store with dependency metadata
        cache_data = {
            'result': result,
            'pass_name': pass_name,
            'dependencies': dependencies or [],
            'timestamp': datetime.utcnow().isoformat()
        }
        
        self.base_cache.put(cache_key, cache_data, ttl_seconds=3600)
        
        # Track dependencies
        if dependencies:
            self._pass_dependencies[pass_name] = dependencies
    
    def get_pass_result(
        self,
        pass_name: str,
        input_hash: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get cached pass result if valid.
        
        Args:
            pass_name: Name of the pass
            input_hash: Hash of input data
            
        Returns:
            Cached result or None
        """
        cache_key = f"pass:{pass_name}:{input_hash}"
        cache_data = self.base_cache.get(cache_key)
        
        if cache_data is None:
            return None
        
        # Check if dependencies are still valid
        if self._are_dependencies_valid(cache_data.get('dependencies', []), input_hash):
            return cache_data['result']
        
        # Dependencies invalid, remove cached result
        self.base_cache.remove(cache_key)
        return None
    
    def invalidate_pass_and_dependents(self, pass_name: str) -> None:
        """
        Invalidate pass and all passes that depend on it.
        
        Args:
            pass_name: Name of the pass to invalidate
        """
        # Find all dependent passes
        dependent_passes = [
            p for p, deps in self._pass_dependencies.items()
            if pass_name in deps
        ]
        
        # Invalidate all related cache entries
        all_passes = [pass_name] + dependent_passes
        keys_to_remove = []
        
        for key in self.base_cache.get_keys():
            if key.startswith('pass:') and any(f"pass:{p}:" in key for p in all_passes):
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            self.base_cache.remove(key)
        
        logger.info(f"Invalidated {len(keys_to_remove)} cache entries for pass {pass_name} and dependents")
    
    def _are_dependencies_valid(self, dependencies: List[str], input_hash: str) -> bool:
        """Check if all dependencies are still valid"""
        for dep_pass in dependencies:
            dep_key = f"pass:{dep_pass}:{input_hash}"
            if self.base_cache.get(dep_key) is None:
                return False
        return True


def create_cache_manager(**kwargs) -> AdvancedCacheManager:
    """
    Factory function to create configured cache manager.
    
    Args:
        **kwargs: Cache configuration parameters
        
    Returns:
        Configured AdvancedCacheManager instance
    """
    return AdvancedCacheManager(**kwargs)
