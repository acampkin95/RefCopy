#!/usr/bin/env python3
"""
Pipeline Error Recovery Framework

Provides comprehensive error recovery mechanisms for pipeline passes:
- Configurable retry policies with exponential backoff
- Circuit breaker pattern for failing passes
- Graceful degradation with fallback results
- Error classification and handling strategies
- Recovery state persistence

Usage:
    recovery_manager = ErrorRecoveryManager()

    # Configure retry for specific pass
    recovery_manager.configure_pass_retry(
        pass_number=4,
        max_retries=3,
        backoff_base=1.0,
        recoverable_errors=[TimeoutError, ConnectionError]
    )

    # Execute with recovery
    result = recovery_manager.execute_with_recovery(
        pass_number=4,
        execute_func=lambda: grooming_detector.analyze(messages),
        fallback_func=lambda: {'overall_risk': 'unknown', 'error': 'Analysis unavailable'}
    )
"""

import logging
import time
import functools
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import (
    Dict, List, Any, Optional, Callable, TypeVar, Generic,
    Type, Tuple
)

logger = logging.getLogger(__name__)

T = TypeVar('T')


class ErrorSeverity(Enum):
    """Severity levels for errors"""
    CRITICAL = "critical"      # Pipeline must stop
    HIGH = "high"              # Pass failed, affects downstream
    MEDIUM = "medium"          # Pass degraded, partial results
    LOW = "low"                # Minor issue, continue normally
    RECOVERABLE = "recoverable"  # Can retry and recover


class RecoveryStrategy(Enum):
    """Error recovery strategies"""
    RETRY = "retry"                    # Retry the operation
    FALLBACK = "fallback"              # Use fallback result
    SKIP = "skip"                      # Skip this pass
    DEGRADE = "degrade"                # Continue with degraded output
    FAIL = "fail"                      # Stop pipeline execution
    CIRCUIT_BREAK = "circuit_break"    # Open circuit, skip until reset


@dataclass
class RetryPolicy:
    """Configuration for retry behavior"""
    max_retries: int = 3
    backoff_base: float = 1.0       # Base delay in seconds
    backoff_multiplier: float = 2.0  # Exponential multiplier
    max_delay: float = 30.0          # Maximum delay between retries
    jitter: float = 0.1              # Random jitter factor (0-1)
    recoverable_errors: List[Type[Exception]] = field(default_factory=list)
    timeout_per_attempt: Optional[float] = None

    def get_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number"""
        import random
        delay = self.backoff_base * (self.backoff_multiplier ** attempt)
        delay = min(delay, self.max_delay)
        # Add jitter
        jitter_range = delay * self.jitter
        delay += random.uniform(-jitter_range, jitter_range)
        return max(0, delay)

    def is_recoverable(self, error: Exception) -> bool:
        """Check if error is recoverable"""
        if not self.recoverable_errors:
            return True  # All errors are recoverable by default
        return any(isinstance(error, err_type) for err_type in self.recoverable_errors)


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker"""
    failure_threshold: int = 5        # Failures before opening
    recovery_timeout: float = 60.0    # Seconds before attempting recovery
    half_open_max_calls: int = 1      # Calls allowed in half-open state
    success_threshold: int = 2        # Successes needed to close circuit


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"       # Normal operation
    OPEN = "open"           # Failing, reject calls
    HALF_OPEN = "half_open" # Testing recovery


@dataclass
class CircuitBreaker:
    """Circuit breaker for a single pass"""
    pass_number: int
    config: CircuitBreakerConfig = field(default_factory=CircuitBreakerConfig)
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[float] = None
    half_open_calls: int = 0

    def record_success(self) -> None:
        """Record successful execution"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self._close()
        elif self.state == CircuitState.CLOSED:
            self.failure_count = 0  # Reset on success

    def record_failure(self) -> None:
        """Record failed execution"""
        self.failure_count += 1
        self.success_count = 0
        self.last_failure_time = time.time()

        if self.state == CircuitState.HALF_OPEN:
            self._open()
        elif self.failure_count >= self.config.failure_threshold:
            self._open()

    def can_execute(self) -> bool:
        """Check if execution is allowed"""
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if self.last_failure_time:
                elapsed = time.time() - self.last_failure_time
                if elapsed >= self.config.recovery_timeout:
                    self._half_open()
                    return True
            return False

        if self.state == CircuitState.HALF_OPEN:
            if self.half_open_calls < self.config.half_open_max_calls:
                self.half_open_calls += 1
                return True
            return False

        return False

    def _open(self) -> None:
        """Open the circuit"""
        self.state = CircuitState.OPEN
        self.half_open_calls = 0
        logger.warning(f"Circuit breaker OPENED for pass {self.pass_number}")

    def _half_open(self) -> None:
        """Set circuit to half-open state"""
        self.state = CircuitState.HALF_OPEN
        self.half_open_calls = 0
        self.success_count = 0
        logger.info(f"Circuit breaker HALF-OPEN for pass {self.pass_number}")

    def _close(self) -> None:
        """Close the circuit"""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.half_open_calls = 0
        logger.info(f"Circuit breaker CLOSED for pass {self.pass_number}")

    def reset(self) -> None:
        """Force reset the circuit"""
        self._close()


@dataclass
class ErrorContext:
    """Context information for an error"""
    pass_number: int
    pass_name: str
    error: Exception
    error_type: str
    attempt: int
    max_attempts: int
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    stack_trace: Optional[str] = None
    input_summary: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            'pass_number': self.pass_number,
            'pass_name': self.pass_name,
            'error': str(self.error),
            'error_type': self.error_type,
            'attempt': self.attempt,
            'max_attempts': self.max_attempts,
            'timestamp': self.timestamp,
            'stack_trace': self.stack_trace,
            'input_summary': self.input_summary
        }


@dataclass
class RecoveryResult(Generic[T]):
    """Result of recovery attempt"""
    success: bool
    result: Optional[T] = None
    strategy_used: RecoveryStrategy = RecoveryStrategy.FAIL
    attempts: int = 0
    total_time: float = 0.0
    error: Optional[Exception] = None
    fallback_used: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            'success': self.success,
            'strategy_used': self.strategy_used.value,
            'attempts': self.attempts,
            'total_time': self.total_time,
            'error': str(self.error) if self.error else None,
            'fallback_used': self.fallback_used
        }


class ErrorRecoveryManager:
    """
    Central manager for pipeline error recovery.

    Coordinates retry policies, circuit breakers, and fallback strategies
    across all pipeline passes.
    """

    # Default recoverable errors
    DEFAULT_RECOVERABLE_ERRORS = [
        TimeoutError,
        ConnectionError,
        IOError,
        MemoryError,
    ]

    def __init__(self):
        """Initialize error recovery manager"""
        self.retry_policies: Dict[int, RetryPolicy] = {}
        self.circuit_breakers: Dict[int, CircuitBreaker] = {}
        self.fallback_funcs: Dict[int, Callable[[], Any]] = {}
        self.error_history: List[ErrorContext] = []
        self.recovery_stats: Dict[int, Dict[str, int]] = {}

        # Default policies for all passes
        self._default_retry_policy = RetryPolicy(
            max_retries=2,
            backoff_base=0.5,
            backoff_multiplier=2.0,
            recoverable_errors=self.DEFAULT_RECOVERABLE_ERRORS
        )

        self._default_circuit_config = CircuitBreakerConfig()

    def configure_pass_retry(
        self,
        pass_number: int,
        max_retries: int = 3,
        backoff_base: float = 1.0,
        backoff_multiplier: float = 2.0,
        max_delay: float = 30.0,
        recoverable_errors: Optional[List[Type[Exception]]] = None,
        timeout_per_attempt: Optional[float] = None
    ) -> None:
        """
        Configure retry policy for a specific pass.

        Args:
            pass_number: Pass number to configure
            max_retries: Maximum retry attempts
            backoff_base: Base delay between retries
            backoff_multiplier: Exponential backoff multiplier
            max_delay: Maximum delay between retries
            recoverable_errors: List of error types that can be retried
            timeout_per_attempt: Optional timeout per attempt
        """
        self.retry_policies[pass_number] = RetryPolicy(
            max_retries=max_retries,
            backoff_base=backoff_base,
            backoff_multiplier=backoff_multiplier,
            max_delay=max_delay,
            recoverable_errors=recoverable_errors or self.DEFAULT_RECOVERABLE_ERRORS,
            timeout_per_attempt=timeout_per_attempt
        )
        logger.debug(f"Configured retry policy for pass {pass_number}")

    def configure_circuit_breaker(
        self,
        pass_number: int,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 1,
        success_threshold: int = 2
    ) -> None:
        """
        Configure circuit breaker for a specific pass.

        Args:
            pass_number: Pass number to configure
            failure_threshold: Failures before opening circuit
            recovery_timeout: Seconds before attempting recovery
            half_open_max_calls: Max calls in half-open state
            success_threshold: Successes needed to close circuit
        """
        config = CircuitBreakerConfig(
            failure_threshold=failure_threshold,
            recovery_timeout=recovery_timeout,
            half_open_max_calls=half_open_max_calls,
            success_threshold=success_threshold
        )
        self.circuit_breakers[pass_number] = CircuitBreaker(
            pass_number=pass_number,
            config=config
        )
        logger.debug(f"Configured circuit breaker for pass {pass_number}")

    def set_fallback(
        self,
        pass_number: int,
        fallback_func: Callable[[], Any]
    ) -> None:
        """
        Set fallback function for a pass.

        Args:
            pass_number: Pass number
            fallback_func: Function that returns fallback result
        """
        self.fallback_funcs[pass_number] = fallback_func

    def execute_with_recovery(
        self,
        pass_number: int,
        pass_name: str,
        execute_func: Callable[[], T],
        fallback_func: Optional[Callable[[], T]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> RecoveryResult[T]:
        """
        Execute a pass with full error recovery.

        Args:
            pass_number: Pass number being executed
            pass_name: Name of the pass
            execute_func: Function to execute
            fallback_func: Optional fallback function
            progress_callback: Optional callback for retry progress

        Returns:
            RecoveryResult with execution outcome
        """
        start_time = time.time()
        fallback = fallback_func or self.fallback_funcs.get(pass_number)
        policy = self.retry_policies.get(pass_number, self._default_retry_policy)

        # Initialize stats for this pass if needed
        if pass_number not in self.recovery_stats:
            self.recovery_stats[pass_number] = {
                'total_executions': 0,
                'successful_executions': 0,
                'retries': 0,
                'fallbacks_used': 0,
                'circuit_breaks': 0
            }

        self.recovery_stats[pass_number]['total_executions'] += 1

        # Check circuit breaker first
        circuit = self.circuit_breakers.get(pass_number)
        if circuit and not circuit.can_execute():
            logger.warning(f"Circuit breaker open for pass {pass_number}, using fallback")
            self.recovery_stats[pass_number]['circuit_breaks'] += 1

            if fallback:
                self.recovery_stats[pass_number]['fallbacks_used'] += 1
                return RecoveryResult(
                    success=True,
                    result=fallback(),
                    strategy_used=RecoveryStrategy.CIRCUIT_BREAK,
                    fallback_used=True,
                    total_time=time.time() - start_time
                )
            else:
                return RecoveryResult(
                    success=False,
                    strategy_used=RecoveryStrategy.CIRCUIT_BREAK,
                    error=Exception("Circuit breaker open, no fallback available"),
                    total_time=time.time() - start_time
                )

        # Attempt execution with retries
        last_error: Optional[Exception] = None
        for attempt in range(policy.max_retries + 1):
            try:
                if progress_callback and attempt > 0:
                    progress_callback(attempt, policy.max_retries)

                result = execute_func()

                # Success - update circuit breaker and return
                if circuit:
                    circuit.record_success()

                self.recovery_stats[pass_number]['successful_executions'] += 1

                return RecoveryResult(
                    success=True,
                    result=result,
                    strategy_used=RecoveryStrategy.RETRY if attempt > 0 else RecoveryStrategy.FALLBACK,
                    attempts=attempt + 1,
                    total_time=time.time() - start_time
                )

            except Exception as e:
                last_error = e
                self.recovery_stats[pass_number]['retries'] += 1

                # Record error context
                import traceback
                error_context = ErrorContext(
                    pass_number=pass_number,
                    pass_name=pass_name,
                    error=e,
                    error_type=type(e).__name__,
                    attempt=attempt + 1,
                    max_attempts=policy.max_retries + 1,
                    stack_trace=traceback.format_exc()
                )
                self.error_history.append(error_context)

                logger.warning(
                    f"Pass {pass_number} failed (attempt {attempt + 1}/{policy.max_retries + 1}): {e}"
                )

                # Check if error is recoverable
                if not policy.is_recoverable(e):
                    logger.error(f"Non-recoverable error in pass {pass_number}: {e}")
                    break

                # Check if we have more retries
                if attempt < policy.max_retries:
                    delay = policy.get_delay(attempt)
                    logger.info(f"Retrying pass {pass_number} in {delay:.2f}s...")
                    time.sleep(delay)

        # All retries exhausted - update circuit breaker
        if circuit:
            circuit.record_failure()

        # Try fallback
        if fallback:
            try:
                logger.info(f"Using fallback for pass {pass_number}")
                self.recovery_stats[pass_number]['fallbacks_used'] += 1
                fallback_result = fallback()
                return RecoveryResult(
                    success=True,
                    result=fallback_result,
                    strategy_used=RecoveryStrategy.FALLBACK,
                    attempts=policy.max_retries + 1,
                    total_time=time.time() - start_time,
                    error=last_error,
                    fallback_used=True
                )
            except Exception as fallback_error:
                logger.error(f"Fallback also failed for pass {pass_number}: {fallback_error}")

        # Complete failure
        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.FAIL,
            attempts=policy.max_retries + 1,
            total_time=time.time() - start_time,
            error=last_error
        )

    def get_circuit_status(self, pass_number: int) -> Optional[Dict[str, Any]]:
        """Get circuit breaker status for a pass"""
        circuit = self.circuit_breakers.get(pass_number)
        if not circuit:
            return None

        return {
            'pass_number': pass_number,
            'state': circuit.state.value,
            'failure_count': circuit.failure_count,
            'success_count': circuit.success_count,
            'last_failure_time': circuit.last_failure_time,
            'can_execute': circuit.can_execute()
        }

    def get_recovery_stats(self) -> Dict[str, Any]:
        """Get overall recovery statistics"""
        total_executions = sum(s['total_executions'] for s in self.recovery_stats.values())
        total_successes = sum(s['successful_executions'] for s in self.recovery_stats.values())
        total_retries = sum(s['retries'] for s in self.recovery_stats.values())
        total_fallbacks = sum(s['fallbacks_used'] for s in self.recovery_stats.values())
        total_circuit_breaks = sum(s['circuit_breaks'] for s in self.recovery_stats.values())

        return {
            'total_executions': total_executions,
            'success_rate': total_successes / max(total_executions, 1),
            'total_retries': total_retries,
            'total_fallbacks_used': total_fallbacks,
            'total_circuit_breaks': total_circuit_breaks,
            'error_count': len(self.error_history),
            'per_pass_stats': self.recovery_stats.copy(),
            'circuit_breaker_states': {
                num: self.get_circuit_status(num)
                for num in self.circuit_breakers
            }
        }

    def get_recent_errors(self, count: int = 10) -> List[Dict[str, Any]]:
        """Get most recent errors"""
        return [e.to_dict() for e in self.error_history[-count:]]

    def reset_circuit(self, pass_number: int) -> bool:
        """Manually reset a circuit breaker"""
        circuit = self.circuit_breakers.get(pass_number)
        if circuit:
            circuit.reset()
            logger.info(f"Circuit breaker reset for pass {pass_number}")
            return True
        return False

    def reset_all_circuits(self) -> None:
        """Reset all circuit breakers"""
        for circuit in self.circuit_breakers.values():
            circuit.reset()
        logger.info("All circuit breakers reset")

    def clear_error_history(self) -> None:
        """Clear error history"""
        self.error_history = []
        logger.info("Error history cleared")


# Decorator for retry with recovery
def with_recovery(
    pass_number: int,
    pass_name: str,
    recovery_manager: Optional[ErrorRecoveryManager] = None,
    fallback_result: Any = None
):
    """
    Decorator to add error recovery to a function.

    Usage:
        @with_recovery(pass_number=4, pass_name="Grooming Detection")
        def analyze_grooming(messages):
            return detector.analyze(messages)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            manager = recovery_manager or _global_recovery_manager

            def execute():
                return func(*args, **kwargs)

            def fallback():
                return fallback_result or {'error': f'{pass_name} unavailable'}

            result = manager.execute_with_recovery(
                pass_number=pass_number,
                pass_name=pass_name,
                execute_func=execute,
                fallback_func=fallback
            )

            if result.success:
                return result.result
            else:
                raise result.error or Exception(f"{pass_name} failed after recovery attempts")

        return wrapper
    return decorator


# Global recovery manager instance
_global_recovery_manager = ErrorRecoveryManager()


def get_recovery_manager() -> ErrorRecoveryManager:
    """Get global error recovery manager instance"""
    return _global_recovery_manager


# Configure default recovery policies for common passes
def configure_default_recovery_policies(manager: Optional[ErrorRecoveryManager] = None) -> None:
    """Configure default recovery policies for all passes"""
    mgr = manager or _global_recovery_manager

    # Behavioral passes - higher retry tolerance
    for pass_num in [4, 5, 6]:
        mgr.configure_pass_retry(
            pass_number=pass_num,
            max_retries=3,
            backoff_base=1.0,
            recoverable_errors=[TimeoutError, MemoryError, ConnectionError]
        )
        mgr.configure_circuit_breaker(
            pass_number=pass_num,
            failure_threshold=5,
            recovery_timeout=60.0
        )

    # Clinical passes - critical, less tolerance
    for pass_num in [21, 22, 23, 24, 25]:
        mgr.configure_pass_retry(
            pass_number=pass_num,
            max_retries=2,
            backoff_base=0.5,
            recoverable_errors=[TimeoutError, MemoryError]
        )
        mgr.configure_circuit_breaker(
            pass_number=pass_num,
            failure_threshold=3,
            recovery_timeout=30.0
        )

    # Risk assessment - most critical
    mgr.configure_pass_retry(
        pass_number=8,
        max_retries=2,
        backoff_base=1.0
    )

    logger.info("Default recovery policies configured")


logger.info("Error Recovery Framework loaded")
