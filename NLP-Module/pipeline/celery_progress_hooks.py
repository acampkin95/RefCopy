#!/usr/bin/env python3
"""
Celery Progress Tracking Hooks for Pipeline Integration

Provides comprehensive progress tracking infrastructure for Celery task integration.
Enables real-time progress updates, task state management, and result reporting.

Features:
- Real-time progress callbacks for Celery tasks
- Pass-level progress tracking with granular updates
- Error recovery hooks with retry logic
- Result aggregation for task completion
- WebSocket-compatible progress events
- Metrics collection integration

Usage with Celery:
    from celery import current_task
    from pipeline.passes.celery_progress_hooks import (
        CeleryProgressTracker,
        create_celery_progress_callback
    )

    @celery_app.task(bind=True)
    def analyze_conversation(self, file_path):
        tracker = CeleryProgressTracker(task=self)
        processor = UnifiedProcessor(config, progress_tracker=tracker)
        result = processor.process_file(file_path)
        return result
"""

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Any, Optional, Callable

logger = logging.getLogger(__name__)


class PipelineStage(Enum):
    """Pipeline execution stages for progress tracking"""
    INITIALIZATION = "initialization"
    DATA_VALIDATION = "data_validation"
    CLINICAL_ANALYSIS = "clinical_analysis"
    BEHAVIORAL_ANALYSIS = "behavioral_analysis"
    COMMUNICATION_ANALYSIS = "communication_analysis"
    TEMPORAL_ANALYSIS = "temporal_analysis"
    PERSON_CENTRIC = "person_centric"
    ADVANCED_ANALYSIS = "advanced_analysis"
    FINALIZATION = "finalization"
    COMPLETED = "completed"
    FAILED = "failed"


class ProgressEventType(Enum):
    """Types of progress events emitted"""
    PIPELINE_STARTED = "pipeline_started"
    STAGE_STARTED = "stage_started"
    STAGE_COMPLETED = "stage_completed"
    PASS_STARTED = "pass_started"
    PASS_COMPLETED = "pass_completed"
    PASS_FAILED = "pass_failed"
    PASS_SKIPPED = "pass_skipped"
    MESSAGE_PROCESSED = "message_processed"
    PROGRESS_UPDATE = "progress_update"
    ERROR_OCCURRED = "error_occurred"
    RETRY_ATTEMPT = "retry_attempt"
    PIPELINE_COMPLETED = "pipeline_completed"
    PIPELINE_FAILED = "pipeline_failed"


@dataclass
class ProgressEvent:
    """Progress event for tracking pipeline execution"""
    event_type: ProgressEventType
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    stage: Optional[PipelineStage] = None
    pass_number: Optional[int] = None
    pass_name: Optional[str] = None
    progress_percent: float = 0.0
    messages_processed: int = 0
    total_messages: int = 0
    current_operation: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'event_type': self.event_type.value,
            'timestamp': self.timestamp,
            'stage': self.stage.value if self.stage else None,
            'pass_number': self.pass_number,
            'pass_name': self.pass_name,
            'progress_percent': self.progress_percent,
            'messages_processed': self.messages_processed,
            'total_messages': self.total_messages,
            'current_operation': self.current_operation,
            'details': self.details,
            'error': self.error
        }


class ProgressCallback(ABC):
    """Abstract base class for progress callbacks"""

    @abstractmethod
    def on_progress(self, event: ProgressEvent) -> None:
        """Handle progress event"""
        pass

    @abstractmethod
    def on_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Handle error event"""
        pass


class CeleryProgressCallback(ProgressCallback):
    """
    Progress callback for Celery task integration.

    Updates Celery task state with progress information for
    real-time monitoring via Celery backend.
    """

    def __init__(self, celery_task: Any):
        """
        Initialize Celery progress callback.

        Args:
            celery_task: Celery task instance (self in @app.task(bind=True))
        """
        self.task = celery_task
        self._last_update_time = 0.0
        self._update_interval = 0.5  # Minimum seconds between updates

    def on_progress(self, event: ProgressEvent) -> None:
        """Update Celery task state with progress"""
        # Throttle updates to avoid overwhelming the broker
        current_time = time.time()
        if current_time - self._last_update_time < self._update_interval:
            # Only skip throttling for important events
            if event.event_type not in (
                ProgressEventType.PIPELINE_STARTED,
                ProgressEventType.PIPELINE_COMPLETED,
                ProgressEventType.PIPELINE_FAILED,
                ProgressEventType.STAGE_COMPLETED,
                ProgressEventType.PASS_FAILED
            ):
                return

        self._last_update_time = current_time

        # Update Celery task state
        if self.task and hasattr(self.task, 'update_state'):
            try:
                self.task.update_state(
                    state='PROGRESS',
                    meta={
                        'current': event.progress_percent,
                        'total': 100,
                        'stage': event.stage.value if event.stage else 'unknown',
                        'pass_number': event.pass_number,
                        'pass_name': event.pass_name,
                        'messages_processed': event.messages_processed,
                        'total_messages': event.total_messages,
                        'current_operation': event.current_operation,
                        'timestamp': event.timestamp,
                        'event_type': event.event_type.value
                    }
                )
            except Exception as e:
                logger.warning(f"Failed to update Celery task state: {e}")

    def on_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Handle error by updating task state"""
        if self.task and hasattr(self.task, 'update_state'):
            try:
                self.task.update_state(
                    state='ERROR',
                    meta={
                        'error': str(error),
                        'error_type': type(error).__name__,
                        'context': context,
                        'timestamp': datetime.now().isoformat()
                    }
                )
            except Exception as e:
                logger.warning(f"Failed to update Celery error state: {e}")


class WebSocketProgressCallback(ProgressCallback):
    """
    Progress callback for WebSocket real-time updates.

    Formats progress events for WebSocket transmission to
    connected clients for live pipeline monitoring.
    """

    def __init__(self, broadcast_func: Optional[Callable[[Dict], None]] = None):
        """
        Initialize WebSocket progress callback.

        Args:
            broadcast_func: Function to broadcast message to WebSocket clients
        """
        self.broadcast = broadcast_func
        self._event_buffer: List[ProgressEvent] = []
        self._buffer_size = 100

    def on_progress(self, event: ProgressEvent) -> None:
        """Broadcast progress event via WebSocket"""
        # Buffer event
        self._event_buffer.append(event)
        if len(self._event_buffer) > self._buffer_size:
            self._event_buffer.pop(0)

        # Broadcast if function provided
        if self.broadcast:
            try:
                self.broadcast({
                    'type': 'pipeline_progress',
                    'data': event.to_dict()
                })
            except Exception as e:
                logger.warning(f"Failed to broadcast progress: {e}")

    def on_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Broadcast error via WebSocket"""
        if self.broadcast:
            try:
                self.broadcast({
                    'type': 'pipeline_error',
                    'data': {
                        'error': str(error),
                        'error_type': type(error).__name__,
                        'context': context,
                        'timestamp': datetime.now().isoformat()
                    }
                })
            except Exception as e:
                logger.warning(f"Failed to broadcast error: {e}")

    def get_recent_events(self, count: int = 10) -> List[Dict]:
        """Get recent progress events"""
        return [e.to_dict() for e in self._event_buffer[-count:]]


@dataclass
class PassProgress:
    """Progress state for a single pass"""
    pass_number: int
    pass_name: str
    status: str = "pending"  # pending, running, completed, failed, skipped
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    execution_time: float = 0.0
    items_processed: int = 0
    total_items: int = 0
    error: Optional[str] = None
    cached: bool = False
    retry_count: int = 0


class CeleryProgressTracker:
    """
    Comprehensive progress tracker for Celery pipeline integration.

    Tracks pipeline execution progress and emits events to registered
    callbacks (Celery, WebSocket, logging, etc.).

    Usage:
        tracker = CeleryProgressTracker(task=self)  # In Celery task
        tracker.start_pipeline(total_passes=35, total_messages=1000)

        for pass_num in range(1, 36):
            tracker.start_pass(pass_num, f"Pass {pass_num}")
            # ... execute pass ...
            tracker.complete_pass(pass_num)

        tracker.complete_pipeline(result)
    """

    # Pass number to stage mapping
    PASS_TO_STAGE = {
        1: PipelineStage.DATA_VALIDATION,
        2: PipelineStage.DATA_VALIDATION,
        3: PipelineStage.DATA_VALIDATION,
        4: PipelineStage.BEHAVIORAL_ANALYSIS,
        5: PipelineStage.BEHAVIORAL_ANALYSIS,
        6: PipelineStage.BEHAVIORAL_ANALYSIS,
        7: PipelineStage.COMMUNICATION_ANALYSIS,
        8: PipelineStage.COMMUNICATION_ANALYSIS,
        9: PipelineStage.TEMPORAL_ANALYSIS,
        10: PipelineStage.TEMPORAL_ANALYSIS,
        11: PipelineStage.PERSON_CENTRIC,
        12: PipelineStage.PERSON_CENTRIC,
        13: PipelineStage.PERSON_CENTRIC,
        14: PipelineStage.PERSON_CENTRIC,
        15: PipelineStage.PERSON_CENTRIC,
        16: PipelineStage.ADVANCED_ANALYSIS,
        17: PipelineStage.ADVANCED_ANALYSIS,
        18: PipelineStage.ADVANCED_ANALYSIS,
        19: PipelineStage.ADVANCED_ANALYSIS,
        20: PipelineStage.ADVANCED_ANALYSIS,
        21: PipelineStage.CLINICAL_ANALYSIS,
        22: PipelineStage.CLINICAL_ANALYSIS,
        23: PipelineStage.CLINICAL_ANALYSIS,
        24: PipelineStage.CLINICAL_ANALYSIS,
        25: PipelineStage.CLINICAL_ANALYSIS,
    }

    # Advanced linguistic passes (26-35) map to ADVANCED_ANALYSIS
    for i in range(26, 36):
        PASS_TO_STAGE[i] = PipelineStage.ADVANCED_ANALYSIS

    def __init__(
        self,
        task: Any = None,
        callbacks: Optional[List[ProgressCallback]] = None
    ):
        """
        Initialize progress tracker.

        Args:
            task: Optional Celery task instance for automatic callback
            callbacks: Optional list of additional progress callbacks
        """
        self.callbacks: List[ProgressCallback] = callbacks or []

        # Auto-add Celery callback if task provided
        if task is not None:
            self.callbacks.append(CeleryProgressCallback(task))

        # Pipeline state
        self.pipeline_id: Optional[str] = None
        self.total_passes: int = 0
        self.completed_passes: int = 0
        self.total_messages: int = 0
        self.messages_processed: int = 0
        self.current_stage: PipelineStage = PipelineStage.INITIALIZATION
        self.current_pass: Optional[int] = None

        # Pass progress tracking
        self.pass_progress: Dict[int, PassProgress] = {}

        # Timing
        self.pipeline_start_time: Optional[float] = None
        self.pipeline_end_time: Optional[float] = None

        # Error tracking
        self.errors: List[Dict[str, Any]] = []
        self.retry_counts: Dict[int, int] = {}

    def add_callback(self, callback: ProgressCallback) -> None:
        """Add a progress callback"""
        self.callbacks.append(callback)

    def _emit_event(self, event: ProgressEvent) -> None:
        """Emit event to all callbacks"""
        for callback in self.callbacks:
            try:
                callback.on_progress(event)
            except Exception as e:
                logger.warning(f"Progress callback failed: {e}")

    def _emit_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Emit error to all callbacks"""
        for callback in self.callbacks:
            try:
                callback.on_error(error, context)
            except Exception as e:
                logger.warning(f"Error callback failed: {e}")

    def start_pipeline(
        self,
        total_passes: int,
        total_messages: int,
        pipeline_id: Optional[str] = None
    ) -> None:
        """
        Start pipeline progress tracking.

        Args:
            total_passes: Total number of passes to execute
            total_messages: Total messages to process
            pipeline_id: Optional pipeline identifier
        """
        self.pipeline_id = pipeline_id or f"pipeline_{int(time.time())}"
        self.total_passes = total_passes
        self.total_messages = total_messages
        self.completed_passes = 0
        self.messages_processed = 0
        self.pipeline_start_time = time.time()
        self.current_stage = PipelineStage.INITIALIZATION

        logger.info(f"Pipeline started: {self.pipeline_id}")

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PIPELINE_STARTED,
            stage=PipelineStage.INITIALIZATION,
            total_messages=total_messages,
            current_operation="Pipeline initialization",
            details={
                'pipeline_id': self.pipeline_id,
                'total_passes': total_passes,
                'total_messages': total_messages
            }
        ))

    def start_stage(self, stage: PipelineStage) -> None:
        """
        Mark a pipeline stage as started.

        Args:
            stage: Pipeline stage starting
        """
        self.current_stage = stage

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.STAGE_STARTED,
            stage=stage,
            progress_percent=self._calculate_progress(),
            current_operation=f"Starting {stage.value}"
        ))

    def complete_stage(self, stage: PipelineStage) -> None:
        """
        Mark a pipeline stage as completed.

        Args:
            stage: Pipeline stage completed
        """
        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.STAGE_COMPLETED,
            stage=stage,
            progress_percent=self._calculate_progress(),
            current_operation=f"Completed {stage.value}"
        ))

    def start_pass(self, pass_number: int, pass_name: str) -> None:
        """
        Mark a pass as started.

        Args:
            pass_number: Pass number starting
            pass_name: Name of the pass
        """
        self.current_pass = pass_number

        # Update stage if needed
        new_stage = self.PASS_TO_STAGE.get(pass_number, PipelineStage.ADVANCED_ANALYSIS)
        if new_stage != self.current_stage:
            self.current_stage = new_stage

        # Initialize pass progress
        self.pass_progress[pass_number] = PassProgress(
            pass_number=pass_number,
            pass_name=pass_name,
            status="running",
            start_time=time.time()
        )

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PASS_STARTED,
            stage=self.current_stage,
            pass_number=pass_number,
            pass_name=pass_name,
            progress_percent=self._calculate_progress(),
            current_operation=f"Executing {pass_name}"
        ))

    def complete_pass(
        self,
        pass_number: int,
        items_processed: int = 0,
        cached: bool = False
    ) -> None:
        """
        Mark a pass as completed.

        Args:
            pass_number: Pass number completed
            items_processed: Number of items processed
            cached: Whether result was from cache
        """
        if pass_number in self.pass_progress:
            progress = self.pass_progress[pass_number]
            progress.status = "completed"
            progress.end_time = time.time()
            progress.execution_time = progress.end_time - (progress.start_time or 0)
            progress.items_processed = items_processed
            progress.cached = cached

        self.completed_passes += 1
        self.current_pass = None

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PASS_COMPLETED,
            stage=self.current_stage,
            pass_number=pass_number,
            pass_name=self.pass_progress.get(pass_number, PassProgress(pass_number, "")).pass_name,
            progress_percent=self._calculate_progress(),
            messages_processed=self.messages_processed,
            total_messages=self.total_messages,
            current_operation=f"Completed pass {pass_number}",
            details={
                'items_processed': items_processed,
                'cached': cached,
                'execution_time': self.pass_progress.get(pass_number, PassProgress(pass_number, "")).execution_time
            }
        ))

    def fail_pass(self, pass_number: int, error: str) -> None:
        """
        Mark a pass as failed.

        Args:
            pass_number: Pass number that failed
            error: Error message
        """
        if pass_number in self.pass_progress:
            progress = self.pass_progress[pass_number]
            progress.status = "failed"
            progress.end_time = time.time()
            progress.execution_time = progress.end_time - (progress.start_time or 0)
            progress.error = error

        self.errors.append({
            'pass_number': pass_number,
            'error': error,
            'timestamp': datetime.now().isoformat()
        })

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PASS_FAILED,
            stage=self.current_stage,
            pass_number=pass_number,
            pass_name=self.pass_progress.get(pass_number, PassProgress(pass_number, "")).pass_name,
            progress_percent=self._calculate_progress(),
            error=error,
            current_operation=f"Pass {pass_number} failed"
        ))

    def skip_pass(self, pass_number: int, reason: str) -> None:
        """
        Mark a pass as skipped.

        Args:
            pass_number: Pass number skipped
            reason: Reason for skipping
        """
        self.pass_progress[pass_number] = PassProgress(
            pass_number=pass_number,
            pass_name=f"Pass {pass_number}",
            status="skipped"
        )

        self.completed_passes += 1  # Count as completed for progress

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PASS_SKIPPED,
            stage=self.current_stage,
            pass_number=pass_number,
            progress_percent=self._calculate_progress(),
            current_operation=f"Skipped pass {pass_number}: {reason}",
            details={'reason': reason}
        ))

    def update_message_progress(self, messages_processed: int) -> None:
        """
        Update message processing progress.

        Args:
            messages_processed: Number of messages processed so far
        """
        self.messages_processed = messages_processed

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.MESSAGE_PROCESSED,
            stage=self.current_stage,
            pass_number=self.current_pass,
            progress_percent=self._calculate_progress(),
            messages_processed=messages_processed,
            total_messages=self.total_messages,
            current_operation=f"Processing messages ({messages_processed}/{self.total_messages})"
        ))

    def report_retry(self, pass_number: int, attempt: int, max_attempts: int) -> None:
        """
        Report a retry attempt.

        Args:
            pass_number: Pass being retried
            attempt: Current attempt number
            max_attempts: Maximum attempts allowed
        """
        self.retry_counts[pass_number] = attempt

        if pass_number in self.pass_progress:
            self.pass_progress[pass_number].retry_count = attempt

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.RETRY_ATTEMPT,
            stage=self.current_stage,
            pass_number=pass_number,
            current_operation=f"Retrying pass {pass_number} (attempt {attempt}/{max_attempts})",
            details={
                'attempt': attempt,
                'max_attempts': max_attempts
            }
        ))

    def complete_pipeline(self, result: Optional[Dict[str, Any]] = None) -> None:
        """
        Mark pipeline as completed.

        Args:
            result: Optional final result dictionary
        """
        self.pipeline_end_time = time.time()
        total_time = self.pipeline_end_time - (self.pipeline_start_time or 0)

        self.current_stage = PipelineStage.COMPLETED

        logger.info(f"Pipeline completed: {self.pipeline_id} in {total_time:.2f}s")

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PIPELINE_COMPLETED,
            stage=PipelineStage.COMPLETED,
            progress_percent=100.0,
            messages_processed=self.total_messages,
            total_messages=self.total_messages,
            current_operation="Pipeline completed",
            details={
                'pipeline_id': self.pipeline_id,
                'total_time': total_time,
                'passes_completed': self.completed_passes,
                'passes_failed': len([p for p in self.pass_progress.values() if p.status == 'failed']),
                'passes_cached': len([p for p in self.pass_progress.values() if p.cached]),
                'errors': len(self.errors),
                'result_summary': {
                    'risk_level': result.get('overall_risk_level') if result else None,
                    'primary_concerns': result.get('primary_concerns', [])[:3] if result else []
                } if result else None
            }
        ))

    def fail_pipeline(self, error: Exception) -> None:
        """
        Mark pipeline as failed.

        Args:
            error: Exception that caused failure
        """
        self.pipeline_end_time = time.time()
        total_time = self.pipeline_end_time - (self.pipeline_start_time or 0)

        self.current_stage = PipelineStage.FAILED

        logger.error(f"Pipeline failed: {self.pipeline_id} - {error}")

        context = {
            'pipeline_id': self.pipeline_id,
            'current_pass': self.current_pass,
            'current_stage': self.current_stage.value if self.current_stage else None,
            'completed_passes': self.completed_passes,
            'total_time': total_time
        }

        self._emit_error(error, context)

        self._emit_event(ProgressEvent(
            event_type=ProgressEventType.PIPELINE_FAILED,
            stage=PipelineStage.FAILED,
            progress_percent=self._calculate_progress(),
            error=str(error),
            current_operation="Pipeline failed",
            details=context
        ))

    def _calculate_progress(self) -> float:
        """Calculate overall progress percentage"""
        if self.total_passes == 0:
            return 0.0

        # Weight passes more than individual messages
        pass_progress = (self.completed_passes / self.total_passes) * 100

        # Add partial progress for current pass based on messages
        if self.current_pass and self.total_messages > 0:
            message_progress = (self.messages_processed / self.total_messages) * (100 / self.total_passes)
            pass_progress += message_progress * 0.5  # Weight message progress less

        return min(99.9, pass_progress)  # Cap at 99.9% until complete

    def get_progress_summary(self) -> Dict[str, Any]:
        """Get current progress summary"""
        return {
            'pipeline_id': self.pipeline_id,
            'current_stage': self.current_stage.value if self.current_stage else None,
            'current_pass': self.current_pass,
            'progress_percent': self._calculate_progress(),
            'completed_passes': self.completed_passes,
            'total_passes': self.total_passes,
            'messages_processed': self.messages_processed,
            'total_messages': self.total_messages,
            'elapsed_time': time.time() - (self.pipeline_start_time or time.time()),
            'errors_count': len(self.errors),
            'pass_details': {
                num: {
                    'name': p.pass_name,
                    'status': p.status,
                    'execution_time': p.execution_time,
                    'cached': p.cached
                }
                for num, p in self.pass_progress.items()
            }
        }


def create_celery_progress_callback(celery_task: Any) -> CeleryProgressCallback:
    """
    Factory function to create a Celery progress callback.

    Args:
        celery_task: Celery task instance

    Returns:
        CeleryProgressCallback instance
    """
    return CeleryProgressCallback(celery_task)


def create_websocket_progress_callback(
    broadcast_func: Optional[Callable[[Dict], None]] = None
) -> WebSocketProgressCallback:
    """
    Factory function to create a WebSocket progress callback.

    Args:
        broadcast_func: Function to broadcast messages

    Returns:
        WebSocketProgressCallback instance
    """
    return WebSocketProgressCallback(broadcast_func)


# Logging-based callback for debugging
class LoggingProgressCallback(ProgressCallback):
    """Progress callback that logs all events"""

    def __init__(self, log_level: int = logging.INFO):
        self.log_level = log_level
        self.logger = logging.getLogger(__name__ + ".progress")

    def on_progress(self, event: ProgressEvent) -> None:
        """Log progress event"""
        self.logger.log(
            self.log_level,
            f"[{event.event_type.value}] {event.current_operation} "
            f"({event.progress_percent:.1f}%)"
        )

    def on_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Log error"""
        self.logger.error(f"Pipeline error: {error}", extra=context)


logger.info("Celery Progress Hooks loaded - ready for task integration")
