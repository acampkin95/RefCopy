# schemas.py - Pydantic schemas
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime
from enum import Enum

class TaskStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"

class AgentState(str, Enum):
    OFFLINE = "offline"
    IDLE = "idle"
    BUSY = "busy"
    DRAINING = "draining"

class TaskCreate(BaseModel):
    command: str
    working_dir: str = "~"
    priority: int = 0
    dependencies: list[str] = Field(default_factory=list)
    timeout_seconds: int = 3600
    max_retries: int = 3
    target_agent: Optional[str] = None
    target_tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

class TaskUpdate(BaseModel):
    priority: Optional[int] = None
    timeout_seconds: Optional[int] = None

class Task(BaseModel):
    id: str
    workflow_id: Optional[str] = None
    agent_id: Optional[str] = None
    command: str
    working_dir: str
    priority: int
    status: TaskStatus
    dependencies: list[str]
    exit_code: Optional[int] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    duration_ms: Optional[float] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retries: int
    max_retries: int
    timeout_seconds: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        from_attributes = True

class AgentHealth(BaseModel):
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    active_tasks: int
    claude_code_version: str
    uptime_seconds: float

class Agent(BaseModel):
    id: str
    hostname: Optional[str] = None
    tailscale_ip: Optional[str] = None
    capabilities: dict[str, Any]
    tags: list[str]
    state: AgentState
    last_seen: datetime
    health: Optional[AgentHealth] = None
    active_task_ids: list[str] = Field(default_factory=list)
    total_tasks_completed: int = 0
    
    class Config:
        from_attributes = True

class WorkflowTaskDef(BaseModel):
    id: str
    command: str
    depends_on: list[str] = Field(default_factory=list)
    priority: int = 0
    working_dir: str = "~"
    timeout_seconds: int = 3600

class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    tasks: list[WorkflowTaskDef]
    metadata: dict[str, Any] = Field(default_factory=dict)

class Workflow(BaseModel):
    id: str
    name: str
    description: Optional[str]
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    tasks: list[Task]
    metadata: dict[str, Any]
    
    class Config:
        from_attributes = True

class StreamChunk(BaseModel):
    task_id: str
    agent_id: str
    chunk_type: str  # stdout, stderr, status
    content: str
    timestamp: float

class DashboardUpdate(BaseModel):
    type: str  # agent_update, task_update, stats_update
    data: dict[str, Any]
    timestamp: float
