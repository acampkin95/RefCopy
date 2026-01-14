# orchestrator.py - Core orchestration logic
from fastapi import WebSocket
from typing import Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import asyncio
import heapq
import time
import uuid
import structlog

from sqlalchemy import select, update, and_
from models import AsyncSessionLocal, TaskModel, AgentModel, WorkflowModel
from schemas import (
    TaskCreate, TaskStatus, AgentState, Task, Agent, AgentHealth,
    Workflow, WorkflowCreate, StreamChunk, DashboardUpdate
)
from redis_client import redis_client

logger = structlog.get_logger()

@dataclass
class LiveAgent:
    """In-memory representation of a connected agent"""
    id: str
    ws: WebSocket
    hostname: str
    capabilities: dict
    tags: list[str]
    state: AgentState = AgentState.IDLE
    health: Optional[AgentHealth] = None
    last_heartbeat: float = field(default_factory=time.time)
    active_tasks: dict[str, str] = field(default_factory=dict)  # task_id -> status
    
    def __lt__(self, other):
        return len(self.active_tasks) < len(other.active_tasks)

class Orchestrator:
    def __init__(self):
        self.agents: dict[str, LiveAgent] = {}
        self.task_queue: list[tuple[int, str]] = []  # (negative_priority, task_id)
        self.task_subscribers: dict[str, set[WebSocket]] = {}
        self.dashboard_subscribers: set[WebSocket] = set()
        self._dispatch_lock = asyncio.Lock()
    
    # === Agent Management ===
    
    async def register_agent(
        self, agent_id: str, ws: WebSocket, capabilities: dict,
        hostname: str = None, tags: list[str] = None
    ):
        self.agents[agent_id] = LiveAgent(
            id=agent_id,
            ws=ws,
            hostname=hostname or "unknown",
            capabilities=capabilities,
            tags=tags or []
        )
        
        # Persist to database
        async with AsyncSessionLocal() as session:
            agent = await session.get(AgentModel, agent_id)
            if agent:
                agent.state = "idle"
                agent.last_seen = datetime.utcnow()
            else:
                agent = AgentModel(
                    id=agent_id,
                    hostname=hostname,
                    capabilities=capabilities,
                    tags=tags or [],
                    state="idle"
                )
                session.add(agent)
            await session.commit()
        
        await self._broadcast_dashboard({
            "type": "agent_online",
            "agent_id": agent_id,
            "hostname": hostname
        })
        
        logger.info("agent_registered", agent_id=agent_id, hostname=hostname)
        await self._try_dispatch()

    async def unregister_agent(self, agent_id: str):
        if agent_id not in self.agents:
            return
        
        agent = self.agents.pop(agent_id)
        
        # Requeue any running tasks
        for task_id in list(agent.active_tasks.keys()):
            await self._requeue_task(task_id)
        
        # Update database
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(AgentModel).where(AgentModel.id == agent_id)
                .values(state="offline", last_seen=datetime.utcnow())
            )
            await session.commit()
        
        await self._broadcast_dashboard({
            "type": "agent_offline",
            "agent_id": agent_id
        })
        
        logger.info("agent_unregistered", agent_id=agent_id)
    
    async def update_heartbeat(self, agent_id: str, data: dict):
        if agent := self.agents.get(agent_id):
            agent.last_heartbeat = time.time()
            agent.state = AgentState(data.get("state", "idle"))
            agent.health = AgentHealth(
                cpu_percent=data.get("cpu_percent", 0),
                memory_percent=data.get("memory_percent", 0),
                disk_percent=data.get("disk_percent", 0),
                active_tasks=len(agent.active_tasks),
                claude_code_version=data.get("claude_code_version", "unknown"),
                uptime_seconds=data.get("uptime_seconds", 0)
            )
            
            # Persist periodically (every 60s via Redis debounce)
            cache_key = f"agent_persist:{agent_id}"
            if not await redis_client.get(cache_key):
                await redis_client.setex(cache_key, 60, "1")
                async with AsyncSessionLocal() as session:
                    await session.execute(
                        update(AgentModel).where(AgentModel.id == agent_id)
                        .values(last_seen=datetime.utcnow())
                    )
                    await session.commit()

    # === Task Management ===
    
    async def submit_task(self, task_create: TaskCreate) -> Task:
        task_id = f"task-{uuid.uuid4().hex[:12]}"
        
        async with AsyncSessionLocal() as session:
            task = TaskModel(
                id=task_id,
                command=task_create.command,
                working_dir=task_create.working_dir,
                priority=task_create.priority,
                dependencies=task_create.dependencies,
                timeout_seconds=task_create.timeout_seconds,
                max_retries=task_create.max_retries,
                metadata_=task_create.metadata,
                status="pending"
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
        
        # Queue if no dependencies or all deps complete
        if not task_create.dependencies:
            heapq.heappush(self.task_queue, (-task_create.priority, task_id))
            await self._try_dispatch()
        else:
            await self._check_dependencies(task_id)
        
        logger.info("task_submitted", task_id=task_id)
        return await self.get_task(task_id)
    
    async def get_task(self, task_id: str) -> Optional[Task]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.id == task_id)
            )
            task = result.scalar_one_or_none()
            if task:
                return Task(
                    id=task.id,
                    workflow_id=task.workflow_id,
                    agent_id=task.agent_id,
                    command=task.command,
                    working_dir=task.working_dir,
                    priority=task.priority,
                    status=TaskStatus(task.status),
                    dependencies=task.dependencies or [],
                    exit_code=task.exit_code,
                    stdout=task.stdout,
                    stderr=task.stderr,
                    duration_ms=task.duration_ms,
                    created_at=task.created_at,
                    started_at=task.started_at,
                    completed_at=task.completed_at,
                    retries=task.retries,
                    max_retries=task.max_retries,
                    timeout_seconds=task.timeout_seconds,
                    metadata=task.metadata_ or {}
                )
        return None

    async def _try_dispatch(self):
        """Match queued tasks to idle agents"""
        async with self._dispatch_lock:
            while self.task_queue:
                idle_agents = [
                    a for a in self.agents.values()
                    if a.state == AgentState.IDLE
                    and len(a.active_tasks) < a.capabilities.get("max_concurrent", 1)
                ]
                
                if not idle_agents:
                    break
                
                _, task_id = heapq.heappop(self.task_queue)
                task = await self.get_task(task_id)
                
                if not task or task.status != TaskStatus.PENDING:
                    continue
                
                # Select best agent (lowest load)
                agent = min(idle_agents, key=lambda a: len(a.active_tasks))
                
                # Update task in DB
                async with AsyncSessionLocal() as session:
                    await session.execute(
                        update(TaskModel).where(TaskModel.id == task_id)
                        .values(
                            status="running",
                            agent_id=agent.id,
                            started_at=datetime.utcnow()
                        )
                    )
                    await session.commit()
                
                agent.active_tasks[task_id] = "running"
                if len(agent.active_tasks) >= agent.capabilities.get("max_concurrent", 1):
                    agent.state = AgentState.BUSY
                
                # Send to agent
                await agent.ws.send_json({
                    "type": "task",
                    "task_id": task_id,
                    "command": task.command,
                    "working_dir": task.working_dir,
                    "timeout_seconds": task.timeout_seconds,
                    "stream": True
                })
                
                await self._broadcast_dashboard({
                    "type": "task_started",
                    "task_id": task_id,
                    "agent_id": agent.id
                })
                
                logger.info("task_dispatched", task_id=task_id, agent_id=agent.id)

    async def handle_task_complete(self, agent_id: str, result: dict):
        task_id = result["task_id"]
        
        async with AsyncSessionLocal() as session:
            status = "complete" if result.get("exit_code", 0) == 0 else "failed"
            await session.execute(
                update(TaskModel).where(TaskModel.id == task_id)
                .values(
                    status=status,
                    exit_code=result.get("exit_code"),
                    stdout=result.get("stdout", ""),
                    stderr=result.get("stderr", ""),
                    duration_ms=result.get("duration_ms"),
                    completed_at=datetime.utcnow()
                )
            )
            
            # Update agent stats
            await session.execute(
                update(AgentModel).where(AgentModel.id == agent_id)
                .values(
                    total_tasks_completed=AgentModel.total_tasks_completed + 1,
                    total_runtime_ms=AgentModel.total_runtime_ms + result.get("duration_ms", 0)
                )
            )
            await session.commit()
        
        # Update live agent state
        if agent := self.agents.get(agent_id):
            agent.active_tasks.pop(task_id, None)
            if not agent.active_tasks:
                agent.state = AgentState.IDLE
        
        # Notify subscribers
        await self._notify_task_subscribers(task_id, {
            "type": "complete",
            "exit_code": result.get("exit_code"),
            "duration_ms": result.get("duration_ms")
        })
        
        await self._broadcast_dashboard({
            "type": "task_complete",
            "task_id": task_id,
            "status": status
        })
        
        # Check if this unlocks dependent tasks
        await self._check_dependent_tasks(task_id)
        await self._try_dispatch()
        
        logger.info("task_completed", task_id=task_id, status=status)

    async def handle_task_stream(self, agent_id: str, data: dict):
        task_id = data["task_id"]
        chunk = StreamChunk(
            task_id=task_id,
            agent_id=agent_id,
            chunk_type=data.get("chunk_type", "stdout"),
            content=data.get("content", ""),
            timestamp=time.time()
        )
        
        # Store in Redis for replay
        await redis_client.lpush(f"stream:{task_id}", chunk.model_dump_json())
        await redis_client.ltrim(f"stream:{task_id}", 0, 999)
        await redis_client.expire(f"stream:{task_id}", 3600)
        
        # Notify subscribers
        await self._notify_task_subscribers(task_id, chunk.model_dump())
    
    async def handle_task_error(self, agent_id: str, data: dict):
        task_id = data["task_id"]
        error = data.get("error", "Unknown error")
        
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.id == task_id)
            )
            task = result.scalar_one_or_none()
            
            if task and task.retries < task.max_retries:
                task.retries += 1
                task.status = "pending"
                task.agent_id = None
                await session.commit()
                heapq.heappush(self.task_queue, (-task.priority, task_id))
                logger.info("task_retry", task_id=task_id, retry=task.retries)
            else:
                await session.execute(
                    update(TaskModel).where(TaskModel.id == task_id)
                    .values(status="failed", stderr=error, completed_at=datetime.utcnow())
                )
                await session.commit()
                logger.error("task_failed", task_id=task_id, error=error)
        
        if agent := self.agents.get(agent_id):
            agent.active_tasks.pop(task_id, None)
            if not agent.active_tasks:
                agent.state = AgentState.IDLE
        
        await self._try_dispatch()

    # === Helper Methods ===
    
    async def _requeue_task(self, task_id: str):
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(TaskModel).where(TaskModel.id == task_id)
                .values(status="pending", agent_id=None, started_at=None)
            )
            result = await session.execute(
                select(TaskModel.priority).where(TaskModel.id == task_id)
            )
            priority = result.scalar_one_or_none() or 0
            await session.commit()
        heapq.heappush(self.task_queue, (-priority, task_id))
    
    async def _check_dependencies(self, task_id: str):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.id == task_id)
            )
            task = result.scalar_one_or_none()
            if not task:
                return
            
            # Check all dependencies
            for dep_id in task.dependencies or []:
                dep_result = await session.execute(
                    select(TaskModel.status).where(TaskModel.id == dep_id)
                )
                dep_status = dep_result.scalar_one_or_none()
                if dep_status != "complete":
                    return
            
            # All deps complete, queue the task
            heapq.heappush(self.task_queue, (-task.priority, task_id))
    
    async def _check_dependent_tasks(self, completed_task_id: str):
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(
                    and_(
                        TaskModel.status == "pending",
                        TaskModel.dependencies.contains([completed_task_id])
                    )
                )
            )
            tasks = result.scalars().all()
            for task in tasks:
                await self._check_dependencies(task.id)

    # === Subscriber Management ===
    
    async def subscribe_to_task(self, task_id: str, ws: WebSocket):
        if task_id not in self.task_subscribers:
            self.task_subscribers[task_id] = set()
        self.task_subscribers[task_id].add(ws)
        
        # Replay any cached stream
        cached = await redis_client.lrange(f"stream:{task_id}", 0, -1)
        for chunk_json in reversed(cached):
            await ws.send_text(chunk_json)
    
    async def unsubscribe_from_task(self, task_id: str, ws: WebSocket):
        if task_id in self.task_subscribers:
            self.task_subscribers[task_id].discard(ws)
    
    async def _notify_task_subscribers(self, task_id: str, data: dict):
        if task_id in self.task_subscribers:
            dead = []
            for ws in self.task_subscribers[task_id]:
                try:
                    await ws.send_json(data)
                except:
                    dead.append(ws)
            for ws in dead:
                self.task_subscribers[task_id].discard(ws)
    
    async def subscribe_dashboard(self, ws: WebSocket):
        self.dashboard_subscribers.add(ws)
    
    async def unsubscribe_dashboard(self, ws: WebSocket):
        self.dashboard_subscribers.discard(ws)
    
    async def _broadcast_dashboard(self, data: dict):
        update = DashboardUpdate(
            type=data.get("type", "update"),
            data=data,
            timestamp=time.time()
        )
        dead = []
        for ws in self.dashboard_subscribers:
            try:
                await ws.send_json(update.model_dump())
            except:
                dead.append(ws)
        for ws in dead:
            self.dashboard_subscribers.discard(ws)

    # === Query Methods ===
    
    async def list_tasks(
        self, status: Optional[TaskStatus] = None, limit: int = 50, offset: int = 0
    ) -> list[Task]:
        async with AsyncSessionLocal() as session:
            query = select(TaskModel).order_by(TaskModel.created_at.desc())
            if status:
                query = query.where(TaskModel.status == status.value)
            query = query.limit(limit).offset(offset)
            result = await session.execute(query)
            tasks = result.scalars().all()
            return [await self.get_task(t.id) for t in tasks]
    
    def list_agents(self) -> list[Agent]:
        return [
            Agent(
                id=a.id,
                hostname=a.hostname,
                capabilities=a.capabilities,
                tags=a.tags,
                state=a.state,
                last_seen=datetime.fromtimestamp(a.last_heartbeat),
                health=a.health,
                active_task_ids=list(a.active_tasks.keys())
            )
            for a in self.agents.values()
        ]
    
    def get_agent(self, agent_id: str) -> Optional[Agent]:
        if a := self.agents.get(agent_id):
            return Agent(
                id=a.id,
                hostname=a.hostname,
                capabilities=a.capabilities,
                tags=a.tags,
                state=a.state,
                last_seen=datetime.fromtimestamp(a.last_heartbeat),
                health=a.health,
                active_task_ids=list(a.active_tasks.keys())
            )
        return None
    
    async def get_stats(self) -> dict:
        async with AsyncSessionLocal() as session:
            total = await session.execute(select(TaskModel))
            pending = await session.execute(
                select(TaskModel).where(TaskModel.status == "pending")
            )
            running = await session.execute(
                select(TaskModel).where(TaskModel.status == "running")
            )
            complete = await session.execute(
                select(TaskModel).where(TaskModel.status == "complete")
            )
            failed = await session.execute(
                select(TaskModel).where(TaskModel.status == "failed")
            )
            
            return {
                "agents_online": len(self.agents),
                "agents_busy": sum(1 for a in self.agents.values() if a.state == AgentState.BUSY),
                "tasks_pending": len(pending.scalars().all()),
                "tasks_running": len(running.scalars().all()),
                "tasks_complete": len(complete.scalars().all()),
                "tasks_failed": len(failed.scalars().all()),
                "queue_depth": len(self.task_queue)
            }

    # === Maintenance ===
    
    async def health_check_loop(self):
        while True:
            await asyncio.sleep(30)
            now = time.time()
            dead = [
                aid for aid, a in self.agents.items()
                if now - a.last_heartbeat > 60
            ]
            for aid in dead:
                logger.warning("agent_timeout", agent_id=aid)
                await self.unregister_agent(aid)
    
    async def load_pending_tasks(self):
        """Load pending tasks from DB on startup"""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.status.in_(["pending", "queued"]))
            )
            tasks = result.scalars().all()
            for task in tasks:
                if not task.dependencies or all(
                    await self._is_complete(d) for d in task.dependencies
                ):
                    heapq.heappush(self.task_queue, (-task.priority, task.id))
            logger.info("loaded_pending_tasks", count=len(tasks))
    
    async def _is_complete(self, task_id: str) -> bool:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel.status).where(TaskModel.id == task_id)
            )
            return result.scalar_one_or_none() == "complete"
    
    # === Control Methods ===
    
    async def cancel_task(self, task_id: str) -> bool:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.id == task_id)
            )
            task = result.scalar_one_or_none()
            if not task or task.status in ["complete", "cancelled"]:
                return False
            
            # If running, send cancel to agent
            if task.agent_id and task.agent_id in self.agents:
                agent = self.agents[task.agent_id]
                await agent.ws.send_json({"type": "cancel", "task_id": task_id})
                agent.active_tasks.pop(task_id, None)
            
            await session.execute(
                update(TaskModel).where(TaskModel.id == task_id)
                .values(status="cancelled", completed_at=datetime.utcnow())
            )
            await session.commit()
        return True

    async def retry_task(self, task_id: str) -> Optional[Task]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel).where(TaskModel.id == task_id)
            )
            task = result.scalar_one_or_none()
            if not task or task.status not in ["failed", "cancelled", "timeout"]:
                return None
            
            task.status = "pending"
            task.retries = 0
            task.exit_code = None
            task.stdout = None
            task.stderr = None
            task.started_at = None
            task.completed_at = None
            task.agent_id = None
            await session.commit()
        
        heapq.heappush(self.task_queue, (-task.priority, task_id))
        await self._try_dispatch()
        return await self.get_task(task_id)
    
    async def drain_agent(self, agent_id: str) -> bool:
        if agent := self.agents.get(agent_id):
            agent.state = AgentState.DRAINING
            await agent.ws.send_json({"type": "drain"})
            return True
        return False
    
    async def force_disconnect_agent(self, agent_id: str):
        if agent := self.agents.get(agent_id):
            await agent.ws.close()
        await self.unregister_agent(agent_id)
    
    # === Workflow Methods ===
    
    async def submit_workflow(self, workflow_create: WorkflowCreate) -> Workflow:
        workflow_id = f"wf-{uuid.uuid4().hex[:12]}"
        
        async with AsyncSessionLocal() as session:
            wf = WorkflowModel(
                id=workflow_id,
                name=workflow_create.name,
                description=workflow_create.description,
                metadata_=workflow_create.metadata,
                status="running"
            )
            session.add(wf)
            
            # Create all tasks
            for task_def in workflow_create.tasks:
                task = TaskModel(
                    id=f"{workflow_id}:{task_def.id}",
                    workflow_id=workflow_id,
                    command=task_def.command,
                    working_dir=task_def.working_dir,
                    priority=task_def.priority,
                    timeout_seconds=task_def.timeout_seconds,
                    dependencies=[f"{workflow_id}:{d}" for d in task_def.depends_on],
                    status="pending"
                )
                session.add(task)
            
            await session.commit()
        
        # Queue tasks with no dependencies
        for task_def in workflow_create.tasks:
            task_id = f"{workflow_id}:{task_def.id}"
            if not task_def.depends_on:
                async with AsyncSessionLocal() as session:
                    result = await session.execute(
                        select(TaskModel.priority).where(TaskModel.id == task_id)
                    )
                    priority = result.scalar_one_or_none() or 0
                heapq.heappush(self.task_queue, (-priority, task_id))
        
        await self._try_dispatch()
        return await self.get_workflow(workflow_id)

    async def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(WorkflowModel).where(WorkflowModel.id == workflow_id)
            )
            wf = result.scalar_one_or_none()
            if not wf:
                return None
            
            tasks_result = await session.execute(
                select(TaskModel).where(TaskModel.workflow_id == workflow_id)
            )
            tasks = [await self.get_task(t.id) for t in tasks_result.scalars().all()]
            
            return Workflow(
                id=wf.id,
                name=wf.name,
                description=wf.description,
                status=TaskStatus(wf.status),
                created_at=wf.created_at,
                started_at=wf.started_at,
                completed_at=wf.completed_at,
                tasks=tasks,
                metadata=wf.metadata_ or {}
            )
    
    async def list_workflows(self, limit: int = 20) -> list[Workflow]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(WorkflowModel).order_by(WorkflowModel.created_at.desc()).limit(limit)
            )
            workflows = result.scalars().all()
            return [await self.get_workflow(w.id) for w in workflows]
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TaskModel.id).where(
                    and_(
                        TaskModel.workflow_id == workflow_id,
                        TaskModel.status.in_(["pending", "running"])
                    )
                )
            )
            task_ids = [r for r in result.scalars().all()]
            
            for task_id in task_ids:
                await self.cancel_task(task_id)
            
            await session.execute(
                update(WorkflowModel).where(WorkflowModel.id == workflow_id)
                .values(status="cancelled", completed_at=datetime.utcnow())
            )
            await session.commit()
        return True
    
    async def send_terminal_command(self, agent_id: str, command: str) -> dict:
        if agent := self.agents.get(agent_id):
            await agent.ws.send_json({
                "type": "terminal",
                "command": command
            })
            return {"status": "sent", "agent_id": agent_id}
        return {"status": "agent_not_found"}
