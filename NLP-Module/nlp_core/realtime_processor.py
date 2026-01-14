#!/usr/bin/env python3
"""
Real-time Processing API

Provides real-time endpoints for NLP processing with WebSocket support
and streaming capabilities for live analysis.
"""

import asyncio
import logging
import json
import time
from typing import Dict, Any, Optional, List, AsyncGenerator
from dataclasses import dataclass, asdict
from datetime import datetime
import uuid

from ..nlp_module import NLPModule, ProcessingResult, ModuleConfig

logger = logging.getLogger(__name__)


@dataclass
class StreamEvent:
    """Event for streaming results"""
    event_id: str
    timestamp: str
    event_type: str  # 'start', 'progress', 'result', 'error'
    data: Dict[str, Any]
    session_id: str


class RealtimeProcessor:
    """
    Real-time NLP processing with streaming support.
    
    Features:
    - WebSocket-like streaming interface
    - Session management
    - Progress tracking
    - Cancellation support
    - Rate limiting
    """
    
    def __init__(
        self,
        nlp_module: NLPModule,
        max_concurrent_sessions: int = 100,
        session_timeout: int = 300  # 5 minutes
    ):
        """
        Initialize real-time processor.
        
        Args:
            nlp_module: Configured NLP module instance
            max_concurrent_sessions: Maximum concurrent processing sessions
            session_timeout: Session timeout in seconds
        """
        self.nlp_module = nlp_module
        self.max_concurrent_sessions = max_concurrent_sessions
        self.session_timeout = session_timeout
        
        # Session management
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.session_results: Dict[str, List[ProcessingResult]] = {}
        
        # Rate limiting
        self.request_times: List[float] = []
        self.rate_limit = 100  # requests per minute
        
        logger.info("Real-time processor initialized")
    
    async def process_stream(
        self,
        text: str,
        session_id: Optional[str] = None,
        include_progress: bool = True
    ) -> AsyncGenerator[StreamEvent, None]:
        """
        Process text with streaming progress updates.
        
        Args:
            text: Input text to analyze
            session_id: Optional session ID for tracking
            include_progress: Whether to include progress events
            
        Yields:
            StreamEvent objects with progress and results
        """
        # Generate session ID if not provided
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        # Check rate limiting
        if not self._check_rate_limit():
            yield StreamEvent(
                event_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow().isoformat(),
                event_type='error',
                data={'error': 'Rate limit exceeded'},
                session_id=session_id
            )
            return
        
        # Check session limits
        if len(self.active_sessions) >= self.max_concurrent_sessions:
            yield StreamEvent(
                event_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow().isoformat(),
                event_type='error',
                data={'error': 'Maximum concurrent sessions exceeded'},
                session_id=session_id
            )
            return
        
        # Start session
        session_start = time.time()
        self.active_sessions[session_id] = {
            'start_time': session_start,
            'text_length': len(text),
            'status': 'processing'
        }
        
        try:
            # Send start event
            yield StreamEvent(
                event_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow().isoformat(),
                event_type='start',
                data={
                    'text_length': len(text),
                    'estimated_duration': self._estimate_processing_time(text)
                },
                session_id=session_id
            )
            
            # Process with progress updates
            if include_progress:
                async for event in self._process_with_progress(text, session_id):
                    yield event
            else:
                # Direct processing
                result = self.nlp_module.process(text)
                yield StreamEvent(
                    event_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow().isoformat(),
                    event_type='result',
                    data={'result': result},
                    session_id=session_id
                )
            
        except Exception as e:
            logger.error(f"Real-time processing failed: {e}")
            yield StreamEvent(
                event_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow().isoformat(),
                event_type='error',
                data={'error': str(e)},
                session_id=session_id
            )
        
        finally:
            # Clean up session
            if session_id in self.active_sessions:
                session_duration = time.time() - session_start
                logger.info(f"Session {session_id} completed in {session_duration:.2f}s")
                del self.active_sessions[session_id]
    
    async def _process_with_progress(
        self,
        text: str,
        session_id: str
    ) -> AsyncGenerator[StreamEvent, None]:
        """
        Process text with detailed progress tracking.
        
        Args:
            text: Input text
            session_id: Session identifier
            
        Yields:
            Progress and result events
        """
        steps = [
            ('validation', 'Validating input', 0.1),
            ('sentiment', 'Analyzing sentiment', 0.3),
            ('behavioral', 'Detecting behavioral patterns', 0.6),
            ('risk_assessment', 'Assessing risk factors', 0.8),
            ('finalization', 'Finalizing results', 1.0)
        ]
        
        for step_name, step_desc, progress in steps:
            # Check if session is still active
            if session_id not in self.active_sessions:
                break
            
            # Simulate processing time
            await asyncio.sleep(0.1)
            
            # Send progress update
            yield StreamEvent(
                event_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow().isoformat(),
                event_type='progress',
                data={
                    'step': step_name,
                    'description': step_desc,
                    'progress': progress
                },
                session_id=session_id
            )
        
        # Final result
        result = self.nlp_module.process(text)
        yield StreamEvent(
            event_id=str(uuid.uuid4()),
            timestamp=datetime.utcnow().isoformat(),
            event_type='result',
            data={'result': result},
            session_id=session_id
        )
    
    def _check_rate_limit(self) -> bool:
        """Check if request is within rate limits"""
        now = time.time()
        # Remove old requests (older than 1 minute)
        self.request_times = [t for t in self.request_times if now - t < 60]
        
        if len(self.request_times) >= self.rate_limit:
            return False
        
        self.request_times.append(now)
        return True
    
    def _estimate_processing_time(self, text: str) -> float:
        """Estimate processing time based on text length"""
        # Base time + per-character time
        base_time = 0.5  # 500ms base
        char_time = len(text) * 0.0001  # 0.1ms per character
        return base_time + char_time
    
    def get_session_status(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get status of an active session"""
        return self.active_sessions.get(session_id)
    
    def cancel_session(self, session_id: str) -> bool:
        """Cancel an active session"""
        if session_id in self.active_sessions:
            self.active_sessions[session_id]['status'] = 'cancelled'
            del self.active_sessions[session_id]
            return True
        return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get real-time processor statistics"""
        return {
            'active_sessions': len(self.active_sessions),
            'max_concurrent_sessions': self.max_concurrent_sessions,
            'rate_limit': self.rate_limit,
            'recent_requests': len(self.request_times),
            'uptime': time.time() - getattr(self, '_start_time', time.time())
        }


class WebSocketHandler:
    """
    WebSocket-like handler for real-time communication.
    
    Provides a simple interface that can be adapted for various
    WebSocket frameworks (FastAPI, Flask-SocketIO, etc.).
    """
    
    def __init__(self, processor: RealtimeProcessor):
        """Initialize WebSocket handler with processor"""
        self.processor = processor
        self.connections: Dict[str, Any] = {}
    
    async def handle_connection(self, connection_id: str, message: Dict[str, Any]) -> None:
        """
        Handle incoming WebSocket message.
        
        Args:
            connection_id: Unique connection identifier
            message: Incoming message with 'type' and 'data'
        """
        msg_type = message.get('type')
        data = message.get('data', {})
        
        if msg_type == 'process':
            await self._handle_process_request(connection_id, data)
        elif msg_type == 'cancel':
            await self._handle_cancel_request(connection_id, data)
        elif msg_type == 'status':
            await self._handle_status_request(connection_id, data)
        else:
            await self._send_error(connection_id, f"Unknown message type: {msg_type}")
    
    async def _handle_process_request(self, connection_id: str, data: Dict[str, Any]) -> None:
        """Handle text processing request"""
        text = data.get('text', '')
        session_id = data.get('session_id')
        include_progress = data.get('include_progress', True)
        
        if not text:
            await self._send_error(connection_id, "Text is required")
            return
        
        try:
            async for event in self.processor.process_stream(
                text, session_id, include_progress
            ):
                await self._send_event(connection_id, event)
        except Exception as e:
            await self._send_error(connection_id, str(e))
    
    async def _handle_cancel_request(self, connection_id: str, data: Dict[str, Any]) -> None:
        """Handle session cancellation request"""
        session_id = data.get('session_id')
        if session_id:
            success = self.processor.cancel_session(session_id)
            await self._send_response(connection_id, {
                'type': 'cancel_response',
                'success': success,
                'session_id': session_id
            })
    
    async def _handle_status_request(self, connection_id: str, data: Dict[str, Any]) -> None:
        """Handle status request"""
        session_id = data.get('session_id')
        if session_id:
            status = self.processor.get_session_status(session_id)
            await self._send_response(connection_id, {
                'type': 'status_response',
                'session_id': session_id,
                'status': status
            })
        else:
            stats = self.processor.get_statistics()
            await self._send_response(connection_id, {
                'type': 'statistics',
                'statistics': stats
            })
    
    async def _send_event(self, connection_id: str, event: StreamEvent) -> None:
        """Send event to connection (implementation specific)"""
        # This would be implemented based on the WebSocket framework
        message = {
            'type': 'event',
            'event': asdict(event)
        }
        await self._send_message(connection_id, message)
    
    async def _send_response(self, connection_id: str, response: Dict[str, Any]) -> None:
        """Send response to connection"""
        await self._send_message(connection_id, response)
    
    async def _send_error(self, connection_id: str, error: str) -> None:
        """Send error to connection"""
        await self._send_response(connection_id, {
            'type': 'error',
            'error': error
        })
    
    async def _send_message(self, connection_id: str, message: Dict[str, Any]) -> None:
        """Send message (implementation specific)"""
        # This would be implemented based on the WebSocket framework
        logger.info(f"Sending to {connection_id}: {message}")
        pass


# Factory function for easy integration
def create_realtime_processor(
    config: Optional[ModuleConfig] = None,
    **kwargs
) -> RealtimeProcessor:
    """
    Create a configured real-time processor.
    
    Args:
        config: Optional NLP module configuration
        **kwargs: Additional processor configuration
        
    Returns:
        Configured RealtimeProcessor instance
    """
    nlp_module = NLPModule(config=config)
    return RealtimeProcessor(nlp_module, **kwargs)
