# main.py - Claude Code Orchestrator Controller
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional
import asyncio
import json
import time
import structlog

from models import Base, engine, AsyncSessionLocal
from models import AgentModel, TaskModel, WorkflowModel
from schemas import (
    Task, TaskCreate, TaskUpdate, Agent, AgentHealth,
    Workflow, WorkflowCreate, TaskStatus, AgentState
)
from orchestrator import Orchestrator
from auth import get_current_user, create_access_token
from redis_client import redis_client

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)
logger = structlog.get_logger()

orchestrator = Orchestrator()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await redis_client.connect()
    asyncio.create_task(orchestrator.health_check_loop())
    asyncio.create_task(orchestrator.load_pending_tasks())
    logger.info("orchestrator_started")
    yield
    # Shutdown
    await redis_client.disconnect()
    logger.info("orchestrator_stopped")

app = FastAPI(
    title="Claude Code Orchestrator",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": time.time()}

# Agent WebSocket endpoint
@app.websocket("/ws/agent/{agent_id}")
async def agent_websocket(websocket: WebSocket, agent_id: str):
    await websocket.accept()
    logger.info("agent_connected", agent_id=agent_id)
    
    try:
        async for message in websocket.iter_json():
            msg_type = message.get("type")
            
            if msg_type == "register":
                await orchestrator.register_agent(
                    agent_id=agent_id,
                    ws=websocket,
                    capabilities=message.get("capabilities", {}),
                    hostname=message.get("hostname"),
                    tags=message.get("tags", [])
                )
            elif msg_type == "heartbeat":
                await orchestrator.update_heartbeat(agent_id, message)
            elif msg_type == "task_complete":
                await orchestrator.handle_task_complete(agent_id, message)
            elif msg_type == "task_stream":
                await orchestrator.handle_task_stream(agent_id, message)
            elif msg_type == "task_error":
                await orchestrator.handle_task_error(agent_id, message)
                
    except WebSocketDisconnect:
        logger.info("agent_disconnected", agent_id=agent_id)
        await orchestrator.unregister_agent(agent_id)
    except Exception as e:
        logger.error("agent_error", agent_id=agent_id, error=str(e))
        await orchestrator.unregister_agent(agent_id)

# Client WebSocket for live streaming
@app.websocket("/ws/stream/{task_id}")
async def task_stream_websocket(websocket: WebSocket, task_id: str):
    await websocket.accept()
    await orchestrator.subscribe_to_task(task_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await orchestrator.unsubscribe_from_task(task_id, websocket)

# Dashboard WebSocket for live updates
@app.websocket("/ws/dashboard")
async def dashboard_websocket(websocket: WebSocket):
    await websocket.accept()
    await orchestrator.subscribe_dashboard(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await orchestrator.unsubscribe_dashboard(websocket)

# Task endpoints
@app.post("/api/tasks", response_model=Task)
async def create_task(task: TaskCreate):
    return await orchestrator.submit_task(task)

@app.get("/api/tasks", response_model=list[Task])
async def list_tasks(
    status: Optional[TaskStatus] = None,
    limit: int = Query(50, le=200),
    offset: int = 0
):
    return await orchestrator.list_tasks(status=status, limit=limit, offset=offset)

@app.get("/api/tasks/{task_id}", response_model=Task)
async def get_task(task_id: str):
    task = await orchestrator.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@app.post("/api/tasks/{task_id}/cancel")
async def cancel_task(task_id: str):
    success = await orchestrator.cancel_task(task_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot cancel task")
    return {"status": "cancelled"}

@app.post("/api/tasks/{task_id}/retry")
async def retry_task(task_id: str):
    task = await orchestrator.retry_task(task_id)
    if not task:
        raise HTTPException(status_code=400, detail="Cannot retry task")
    return task

# Workflow endpoints
@app.post("/api/workflows", response_model=Workflow)
async def create_workflow(workflow: WorkflowCreate):
    return await orchestrator.submit_workflow(workflow)

@app.get("/api/workflows", response_model=list[Workflow])
async def list_workflows(limit: int = Query(20, le=100)):
    return await orchestrator.list_workflows(limit=limit)

@app.get("/api/workflows/{workflow_id}", response_model=Workflow)
async def get_workflow(workflow_id: str):
    workflow = await orchestrator.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow

@app.post("/api/workflows/{workflow_id}/cancel")
async def cancel_workflow(workflow_id: str):
    success = await orchestrator.cancel_workflow(workflow_id)
    return {"status": "cancelled" if success else "failed"}

# Agent endpoints
@app.get("/api/agents", response_model=list[Agent])
async def list_agents():
    return orchestrator.list_agents()

@app.get("/api/agents/{agent_id}", response_model=Agent)
async def get_agent(agent_id: str):
    agent = orchestrator.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent

@app.post("/api/agents/{agent_id}/drain")
async def drain_agent(agent_id: str):
    success = await orchestrator.drain_agent(agent_id)
    return {"status": "draining" if success else "failed"}

@app.delete("/api/agents/{agent_id}")
async def remove_agent(agent_id: str):
    await orchestrator.force_disconnect_agent(agent_id)
    return {"status": "removed"}

# Stats endpoint
@app.get("/api/stats")
async def get_stats():
    return await orchestrator.get_stats()

# Terminal session - executes on specified agent
@app.post("/api/terminal/{agent_id}")
async def send_terminal_command(agent_id: str, command: str):
    return await orchestrator.send_terminal_command(agent_id, command)
