#!/usr/bin/env python3
# agent_daemon.py - Claude Code Orchestrator Agent
"""
Remote agent that connects to the central orchestrator,
receives tasks, executes Claude Code, and streams results back.
"""

import asyncio
import subprocess
import psutil
import json
import os
import sys
import signal
import hashlib
import platform
from dataclasses import dataclass, asdict, field
from enum import Enum
from typing import Optional, Dict
from pathlib import Path
import websockets
from websockets.exceptions import ConnectionClosed
import argparse
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

class AgentState(Enum):
    IDLE = "idle"
    BUSY = "busy"
    DRAINING = "draining"

@dataclass
class AgentConfig:
    controller_url: str
    agent_id: Optional[str] = None
    max_concurrent: int = 4
    tags: list = field(default_factory=list)
    working_dir: str = str(Path.home())
    heartbeat_interval: int = 10
    reconnect_delay: int = 5

class ClaudeCodeAgent:
    def __init__(self, config: AgentConfig):
        self.config = config
        self.agent_id = config.agent_id or self._generate_agent_id()
        self.state = AgentState.IDLE
        self.active_tasks: Dict[str, asyncio.subprocess.Process] = {}
        self.ws = None
        self.start_time = None
        self._shutdown = False
    
    def _generate_agent_id(self) -> str:
        hostname = platform.node()
        unique = f"{hostname}-{os.getpid()}-{os.urandom(4).hex()}"
        return hashlib.sha256(unique.encode()).hexdigest()[:16]
    
    async def connect(self):
        self.start_time = asyncio.get_event_loop().time()
        
        while not self._shutdown:
            try:
                url = f"{self.config.controller_url}/ws/agent/{self.agent_id}"
                logger.info(f"Connecting to {url}")
                
                async with websockets.connect(
                    url,
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=5
                ) as ws:
                    self.ws = ws
                    await self._register()
                    
                    # Run listener and heartbeat concurrently
                    listener_task = asyncio.create_task(self._listen())
                    heartbeat_task = asyncio.create_task(self._heartbeat_loop())
                    
                    done, pending = await asyncio.wait(
                        [listener_task, heartbeat_task],
                        return_when=asyncio.FIRST_COMPLETED
                    )
                    
                    for task in pending:
                        task.cancel()
                        
            except ConnectionClosed as e:
                logger.warning(f"Connection closed: {e}")
            except Exception as e:
                logger.error(f"Connection error: {e}")
            
            if not self._shutdown:
                logger.info(f"Reconnecting in {self.config.reconnect_delay}s...")
                await asyncio.sleep(self.config.reconnect_delay)
    
    async def _register(self):
        claude_version = await self._get_claude_version()
        await self.ws.send(json.dumps({
            "type": "register",
            "agent_id": self.agent_id,
            "hostname": platform.node(),
            "tags": self.config.tags,
            "capabilities": {
                "claude_code": True,
                "max_concurrent": self.config.max_concurrent,
                "platform": platform.system(),
                "claude_version": claude_version
            }
        }))
        logger.info(f"Registered as {self.agent_id}")

    async def _heartbeat_loop(self):
        while not self._shutdown:
            await asyncio.sleep(self.config.heartbeat_interval)
            try:
                await self.ws.send(json.dumps({
                    "type": "heartbeat",
                    "agent_id": self.agent_id,
                    "state": self.state.value,
                    "cpu_percent": psutil.cpu_percent(),
                    "memory_percent": psutil.virtual_memory().percent,
                    "disk_percent": psutil.disk_usage('/').percent,
                    "active_tasks": len(self.active_tasks),
                    "uptime_seconds": asyncio.get_event_loop().time() - self.start_time,
                    "claude_code_version": await self._get_claude_version()
                }))
            except Exception as e:
                logger.error(f"Heartbeat failed: {e}")
                break
    
    async def _listen(self):
        try:
            async for message in self.ws:
                msg = json.loads(message)
                msg_type = msg.get("type")
                
                if msg_type == "task":
                    asyncio.create_task(self._execute_task(msg))
                elif msg_type == "cancel":
                    await self._cancel_task(msg["task_id"])
                elif msg_type == "drain":
                    self.state = AgentState.DRAINING
                    logger.info("Entering drain mode")
                elif msg_type == "terminal":
                    asyncio.create_task(self._execute_terminal(msg))
                elif msg_type == "ping":
                    await self.ws.send(json.dumps({"type": "pong"}))
        except ConnectionClosed:
            raise
        except Exception as e:
            logger.error(f"Listen error: {e}")

    async def _execute_task(self, msg: dict):
        task_id = msg["task_id"]
        command = msg["command"]
        working_dir = msg.get("working_dir", self.config.working_dir)
        timeout = msg.get("timeout_seconds", 3600)
        stream = msg.get("stream", True)
        
        logger.info(f"Executing task {task_id}: {command[:50]}...")
        
        self.state = AgentState.BUSY
        start_time = asyncio.get_event_loop().time()
        
        try:
            # Expand ~ in working directory
            cwd = os.path.expanduser(working_dir)
            
            proc = await asyncio.create_subprocess_exec(
                "claude", "-p", command,
                "--output-format", "stream-json" if stream else "json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd
            )
            self.active_tasks[task_id] = proc
            
            stdout_chunks = []
            stderr_chunks = []
            
            # Stream output in real-time
            if stream:
                async def stream_output(stream, chunk_type):
                    async for line in stream:
                        decoded = line.decode('utf-8', errors='replace')
                        if chunk_type == "stdout":
                            stdout_chunks.append(decoded)
                        else:
                            stderr_chunks.append(decoded)
                        await self.ws.send(json.dumps({
                            "type": "task_stream",
                            "task_id": task_id,
                            "chunk_type": chunk_type,
                            "content": decoded
                        }))
                
                await asyncio.gather(
                    stream_output(proc.stdout, "stdout"),
                    stream_output(proc.stderr, "stderr")
                )
            
            try:
                await asyncio.wait_for(proc.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                proc.terminate()
                await asyncio.sleep(2)
                if proc.returncode is None:
                    proc.kill()
                raise TimeoutError(f"Task {task_id} timed out after {timeout}s")
            
            duration = (asyncio.get_event_loop().time() - start_time) * 1000
            
            await self.ws.send(json.dumps({
                "type": "task_complete",
                "task_id": task_id,
                "exit_code": proc.returncode,
                "stdout": "".join(stdout_chunks) if not stream else "",
                "stderr": "".join(stderr_chunks),
                "duration_ms": duration
            }))
            
            logger.info(f"Task {task_id} completed with exit code {proc.returncode}")
            
        except TimeoutError as e:
            await self.ws.send(json.dumps({
                "type": "task_error",
                "task_id": task_id,
                "error": str(e)
            }))
        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            await self.ws.send(json.dumps({
                "type": "task_error",
                "task_id": task_id,
                "error": str(e)
            }))
        finally:
            self.active_tasks.pop(task_id, None)
            if not self.active_tasks and self.state != AgentState.DRAINING:
                self.state = AgentState.IDLE

    async def _execute_terminal(self, msg: dict):
        """Execute a raw terminal command (not Claude Code)"""
        command = msg["command"]
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()
            await self.ws.send(json.dumps({
                "type": "terminal_result",
                "command": command,
                "stdout": stdout.decode('utf-8', errors='replace'),
                "stderr": stderr.decode('utf-8', errors='replace'),
                "exit_code": proc.returncode
            }))
        except Exception as e:
            await self.ws.send(json.dumps({
                "type": "terminal_error",
                "command": command,
                "error": str(e)
            }))
    
    async def _cancel_task(self, task_id: str):
        if proc := self.active_tasks.get(task_id):
            logger.info(f"Cancelling task {task_id}")
            proc.terminate()
            await asyncio.sleep(2)
            if proc.returncode is None:
                proc.kill()
            self.active_tasks.pop(task_id, None)
    
    async def _get_claude_version(self) -> str:
        try:
            proc = await asyncio.create_subprocess_exec(
                "claude", "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL
            )
            out, _ = await proc.communicate()
            return out.decode().strip()
        except:
            return "unknown"
    
    def shutdown(self):
        logger.info("Shutting down agent...")
        self._shutdown = True
        # Cancel all running tasks
        for task_id, proc in list(self.active_tasks.items()):
            proc.terminate()


def main():
    parser = argparse.ArgumentParser(description='Claude Code Orchestrator Agent')
    parser.add_argument(
        '--controller', '-c',
        required=True,
        help='WebSocket URL of the controller (e.g., wss://orchestrator.internal:8080)'
    )
    parser.add_argument(
        '--id', '-i',
        default=None,
        help='Agent ID (auto-generated if not specified)'
    )
    parser.add_argument(
        '--max-concurrent', '-m',
        type=int,
        default=4,
        help='Maximum concurrent tasks (default: 4)'
    )
    parser.add_argument(
        '--tags', '-t',
        nargs='*',
        default=[],
        help='Agent tags for task routing'
    )
    parser.add_argument(
        '--working-dir', '-w',
        default=str(Path.home()),
        help='Default working directory for tasks'
    )
    
    args = parser.parse_args()
    
    config = AgentConfig(
        controller_url=args.controller,
        agent_id=args.id,
        max_concurrent=args.max_concurrent,
        tags=args.tags,
        working_dir=args.working_dir
    )
    
    agent = ClaudeCodeAgent(config)
    
    # Handle shutdown signals
    def signal_handler(sig, frame):
        agent.shutdown()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Run the agent
    asyncio.run(agent.connect())

if __name__ == "__main__":
    main()
