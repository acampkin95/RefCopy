#!/usr/bin/env python3
"""
Performance Monitor

Advanced performance monitoring and profiling for the NLP Module.
Provides real-time metrics, bottleneck detection, and optimization insights.
"""

import time
import threading
import psutil
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from collections import deque, defaultdict
import functools
import json
import traceback

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetric:
    """Single performance metric"""
    name: str
    value: float
    unit: str
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'name': self.name,
            'value': self.value,
            'unit': self.unit,
            'timestamp': self.timestamp.isoformat(),
            'tags': self.tags
        }


@dataclass
class FunctionProfile:
    """Profile data for a function"""
    function_name: str
    call_count: int = 0
    total_time: float = 0.0
    avg_time: float = 0.0
    min_time: float = float('inf')
    max_time: float = 0.0
    last_called: Optional[datetime] = None
    error_count: int = 0
    memory_usage: float = 0.0
    
    def update(self, execution_time: float, memory_delta: float = 0.0, had_error: bool = False) -> None:
        """Update profile with new execution data"""
        self.call_count += 1
        self.total_time += execution_time
        self.avg_time = self.total_time / self.call_count
        self.min_time = min(self.min_time, execution_time)
        self.max_time = max(self.max_time, execution_time)
        self.last_called = datetime.utcnow()
        self.memory_usage += memory_delta
        
        if had_error:
            self.error_count += 1
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'function_name': self.function_name,
            'call_count': self.call_count,
            'total_time': self.total_time,
            'avg_time': self.avg_time,
            'min_time': self.min_time,
            'max_time': self.max_time,
            'last_called': self.last_called.isoformat() if self.last_called else None,
            'error_count': self.error_count,
            'memory_usage': self.memory_usage,
            'error_rate': self.error_count / self.call_count if self.call_count > 0 else 0.0
        }


class PerformanceMonitor:
    """
    Advanced performance monitoring for NLP operations.
    
    Features:
    - Real-time metrics collection
    - Function profiling
    - Memory usage tracking
    - Bottleneck detection
    - Performance alerts
    - Historical data analysis
    """
    
    def __init__(
        self,
        max_history: int = 10000,
        alert_thresholds: Optional[Dict[str, float]] = None,
        enable_system_monitoring: bool = True
    ):
        """
        Initialize performance monitor.
        
        Args:
            max_history: Maximum number of metrics to keep in history
            alert_thresholds: Thresholds for performance alerts
            enable_system_monitoring: Enable system-level monitoring
        """
        self.max_history = max_history
        self.alert_thresholds = alert_thresholds or {
            'memory_usage_mb': 1000,
            'cpu_usage_percent': 80,
            'execution_time_seconds': 10,
            'error_rate_percent': 5
        }
        self.enable_system_monitoring = enable_system_monitoring
        
        # Metrics storage
        self.metrics: deque = deque(maxlen=max_history)
        self.function_profiles: Dict[str, FunctionProfile] = {}
        self.system_metrics: deque = deque(maxlen=1000)
        
        # Monitoring state
        self._lock = threading.RLock()
        self._monitoring_active = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._alerts: List[Dict[str, Any]] = []
        
        # Process handle for system monitoring
        self.process = psutil.Process()
        
        logger.info("Performance monitor initialized")
    
    def start_monitoring(self, interval: float = 1.0) -> None:
        """
        Start background monitoring.
        
        Args:
            interval: Monitoring interval in seconds
        """
        if self._monitoring_active:
            logger.warning("Monitoring already active")
            return
        
        self._monitoring_active = True
        self._monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            args=(interval,),
            daemon=True
        )
        self._monitor_thread.start()
        logger.info(f"Started performance monitoring with {interval}s interval")
    
    def stop_monitoring(self) -> None:
        """Stop background monitoring"""
        self._monitoring_active = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        logger.info("Stopped performance monitoring")
    
    def record_metric(
        self,
        name: str,
        value: float,
        unit: str = '',
        tags: Optional[Dict[str, str]] = None
    ) -> None:
        """
        Record a performance metric.
        
        Args:
            name: Metric name
            value: Metric value
            unit: Unit of measurement
            tags: Additional tags for categorization
        """
        metric = PerformanceMetric(
            name=name,
            value=value,
            unit=unit,
            timestamp=datetime.utcnow(),
            tags=tags or {}
        )
        
        with self._lock:
            self.metrics.append(metric)
        
        # Check for alerts
        self._check_metric_alerts(metric)
    
    def profile_function(self, name: Optional[str] = None) -> Callable:
        """
        Decorator to profile function performance.
        
        Args:
            name: Custom function name for profiling
            
        Returns:
            Decorated function
        """
        def decorator(func: Callable) -> Callable:
            profile_name = name or f"{func.__module__}.{func.__name__}"
            
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # Start profiling
                start_time = time.time()
                start_memory = self.process.memory_info().rss / 1024 / 1024  # MB
                
                had_error = False
                try:
                    result = func(*args, **kwargs)
                    return result
                except Exception as e:
                    had_error = True
                    raise
                finally:
                    # End profiling
                    end_time = time.time()
                    end_memory = self.process.memory_info().rss / 1024 / 1024  # MB
                    
                    execution_time = end_time - start_time
                    memory_delta = end_memory - start_memory
                    
                    # Update profile
                    with self._lock:
                        if profile_name not in self.function_profiles:
                            self.function_profiles[profile_name] = FunctionProfile(profile_name)
                        
                        self.function_profiles[profile_name].update(
                            execution_time, memory_delta, had_error
                        )
                    
                    # Record metrics
                    self.record_metric(
                        f"function_execution_time",
                        execution_time,
                        "seconds",
                        {"function": profile_name}
                    )
                    
                    if memory_delta != 0:
                        self.record_metric(
                            f"function_memory_delta",
                            memory_delta,
                            "MB",
                            {"function": profile_name}
                        )
            
            return wrapper
        return decorator
    
    def get_function_profile(self, function_name: str) -> Optional[FunctionProfile]:
        """Get profile data for a specific function"""
        with self._lock:
            return self.function_profiles.get(function_name)
    
    def get_all_profiles(self) -> Dict[str, FunctionProfile]:
        """Get all function profiles"""
        with self._lock:
            return dict(self.function_profiles)
    
    def get_metrics(
        self,
        name: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> List[PerformanceMetric]:
        """
        Get metrics with optional filtering.
        
        Args:
            name: Filter by metric name
            since: Filter by timestamp
            limit: Maximum number of metrics to return
            
        Returns:
            List of matching metrics
        """
        with self._lock:
            metrics = list(self.metrics)
        
        # Apply filters
        if name:
            metrics = [m for m in metrics if m.name == name]
        
        if since:
            metrics = [m for m in metrics if m.timestamp >= since]
        
        # Sort by timestamp (newest first)
        metrics.sort(key=lambda m: m.timestamp, reverse=True)
        
        # Apply limit
        if limit:
            metrics = metrics[:limit]
        
        return metrics
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get current system metrics"""
        try:
            memory_info = self.process.memory_info()
            cpu_percent = self.process.cpu_percent()
            
            return {
                'memory_usage_mb': memory_info.rss / 1024 / 1024,
                'memory_vms_mb': memory_info.vms / 1024 / 1024,
                'cpu_percent': cpu_percent,
                'thread_count': self.process.num_threads(),
                'open_files': len(self.process.open_files()),
                'timestamp': datetime.utcnow().isoformat()
            }
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            logger.warning(f"Could not get system metrics: {e}")
            return {}
    
    def detect_bottlenecks(self) -> List[Dict[str, Any]]:
        """
        Detect performance bottlenecks.
        
        Returns:
            List of detected bottlenecks with recommendations
        """
        bottlenecks = []
        
        with self._lock:
            profiles = dict(self.function_profiles)
        
        # Check for slow functions
        for name, profile in profiles.items():
            if profile.avg_time > self.alert_thresholds.get('execution_time_seconds', 10):
                bottlenecks.append({
                    'type': 'slow_function',
                    'function': name,
                    'avg_time': profile.avg_time,
                    'call_count': profile.call_count,
                    'recommendation': f"Consider optimizing {name} or implementing caching"
                })
            
            if profile.error_count > 0:
                error_rate = profile.error_count / profile.call_count
                threshold = self.alert_thresholds.get('error_rate_percent', 5) / 100
                if error_rate > threshold:
                    bottlenecks.append({
                        'type': 'high_error_rate',
                        'function': name,
                        'error_rate': error_rate,
                        'error_count': profile.error_count,
                        'recommendation': f"Review error handling in {name}"
                    })
            
            if profile.memory_usage > 100:  # 100MB memory usage
                bottlenecks.append({
                    'type': 'high_memory_usage',
                    'function': name,
                    'memory_usage_mb': profile.memory_usage,
                    'recommendation': f"Optimize memory usage in {name}, consider streaming or chunking"
                })
        
        # Check system metrics
        system_metrics = self.get_system_metrics()
        if system_metrics.get('memory_usage_mb', 0) > self.alert_thresholds.get('memory_usage_mb', 1000):
            bottlenecks.append({
                'type': 'high_memory_usage_system',
                'memory_usage_mb': system_metrics['memory_usage_mb'],
                'recommendation': 'Consider implementing memory limits or cache cleanup'
            })
        
        if system_metrics.get('cpu_percent', 0) > self.alert_thresholds.get('cpu_usage_percent', 80):
            bottlenecks.append({
                'type': 'high_cpu_usage',
                'cpu_percent': system_metrics['cpu_percent'],
                'recommendation': 'Consider optimizing algorithms or implementing parallel processing'
            })
        
        return bottlenecks
    
    def get_performance_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive performance report.
        
        Returns:
            Performance report with metrics, profiles, and insights
        """
        with self._lock:
            profiles = dict(self.function_profiles)
            recent_metrics = list(self.metrics)[-100:]  # Last 100 metrics
        
        # Calculate summary statistics
        total_calls = sum(p.call_count for p in profiles.values())
        total_execution_time = sum(p.total_time for p in profiles.values())
        total_errors = sum(p.error_count for p in profiles.values())
        
        # Find slowest and most called functions
        slowest_functions = sorted(
            profiles.items(),
            key=lambda x: x[1].avg_time,
            reverse=True
        )[:5]
        
        most_called_functions = sorted(
            profiles.items(),
            key=lambda x: x[1].call_count,
            reverse=True
        )[:5]
        
        # Detect bottlenecks
        bottlenecks = self.detect_bottlenecks()
        
        # System metrics
        system_metrics = self.get_system_metrics()
        
        return {
            'summary': {
                'total_function_calls': total_calls,
                'total_execution_time': total_execution_time,
                'total_errors': total_errors,
                'error_rate': total_errors / total_calls if total_calls > 0 else 0,
                'functions_monitored': len(profiles)
            },
            'slowest_functions': [
                {'name': name, **profile.to_dict()} for name, profile in slowest_functions
            ],
            'most_called_functions': [
                {'name': name, **profile.to_dict()} for name, profile in most_called_functions
            ],
            'bottlenecks': bottlenecks,
            'system_metrics': system_metrics,
            'recent_alerts': self._alerts[-10:],  # Last 10 alerts
            'monitoring_status': {
                'active': self._monitoring_active,
                'metrics_count': len(self.metrics),
                'max_history': self.max_history
            }
        }
    
    def reset_metrics(self) -> None:
        """Reset all collected metrics and profiles"""
        with self._lock:
            self.metrics.clear()
            self.function_profiles.clear()
            self.system_metrics.clear()
            self._alerts.clear()
        
        logger.info("Performance metrics reset")
    
    def export_metrics(self, filepath: str, format: str = 'json') -> None:
        """
        Export metrics to file.
        
        Args:
            filepath: Output file path
            format: Export format ('json', 'csv')
        """
        report = self.get_performance_report()
        
        if format == 'json':
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, default=str)
        elif format == 'csv':
            import csv
            with open(filepath, 'w', newline='') as f:
                writer = csv.writer(f)
                # Write header
                writer.writerow(['metric_name', 'value', 'unit', 'timestamp', 'tags'])
                
                # Write metrics
                for metric in self.metrics:
                    writer.writerow([
                        metric.name,
                        metric.value,
                        metric.unit,
                        metric.timestamp.isoformat(),
                        json.dumps(metric.tags)
                    ])
        else:
            raise ValueError(f"Unsupported export format: {format}")
        
        logger.info(f"Metrics exported to {filepath}")
    
    def _monitoring_loop(self, interval: float) -> None:
        """Background monitoring loop"""
        while self._monitoring_active:
            try:
                if self.enable_system_monitoring:
                    system_metrics = self.get_system_metrics()
                    
                    # Record system metrics
                    for name, value in system_metrics.items():
                        if name != 'timestamp' and isinstance(value, (int, float)):
                            self.record_metric(f"system_{name}", value, name.split('_')[-1])
                    
                    self.system_metrics.append(system_metrics)
                
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"Monitoring loop error: {e}")
                time.sleep(interval)
    
    def _check_metric_alerts(self, metric: PerformanceMetric) -> None:
        """Check if metric triggers any alerts"""
        alert_threshold = self.alert_thresholds.get(metric.name)
        if alert_threshold and metric.value > alert_threshold:
            alert = {
                'timestamp': datetime.utcnow().isoformat(),
                'metric': metric.name,
                'value': metric.value,
                'threshold': alert_threshold,
                'severity': 'warning' if metric.value < alert_threshold * 1.5 else 'critical'
            }
            self._alerts.append(alert)
            logger.warning(f"Performance alert: {metric.name} = {metric.value} (threshold: {alert_threshold})")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.stop_monitoring()


# Global performance monitor instance
_global_monitor: Optional[PerformanceMonitor] = None


def get_global_monitor() -> PerformanceMonitor:
    """Get or create global performance monitor"""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = PerformanceMonitor()
    return _global_monitor


def profile_function(name: Optional[str] = None) -> Callable:
    """Global function profiling decorator"""
    return get_global_monitor().profile_function(name)


def record_metric(name: str, value: float, unit: str = '', tags: Optional[Dict[str, str]] = None) -> None:
    """Record metric to global monitor"""
    get_global_monitor().record_metric(name, value, unit, tags)


def start_monitoring(interval: float = 1.0) -> None:
    """Start global monitoring"""
    get_global_monitor().start_monitoring(interval)


def stop_monitoring() -> None:
    """Stop global monitoring"""
    if _global_monitor:
        _global_monitor.stop_monitoring()
