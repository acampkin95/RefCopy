# models.py - SQLAlchemy models for persistence
from sqlalchemy import Column, String, Integer, Float, Text, DateTime, JSON, Enum, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, relationship
from datetime import datetime
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/orchestrator.db")
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class AgentModel(Base):
    __tablename__ = "agents"
    
    id = Column(String(64), primary_key=True)
    hostname = Column(String(255))
    tailscale_ip = Column(String(45))
    capabilities = Column(JSON, default=dict)
    tags = Column(JSON, default=list)
    state = Column(String(20), default="offline")
    last_seen = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    total_tasks_completed = Column(Integer, default=0)
    total_runtime_ms = Column(Float, default=0)
    
    tasks = relationship("TaskModel", back_populates="agent")


class TaskModel(Base):
    __tablename__ = "tasks"
    
    id = Column(String(64), primary_key=True)
    workflow_id = Column(String(64), ForeignKey("workflows.id"), nullable=True)
    agent_id = Column(String(64), ForeignKey("agents.id"), nullable=True)
    command = Column(Text, nullable=False)
    working_dir = Column(String(512), default="~")
    priority = Column(Integer, default=0)
    status = Column(String(20), default="pending")
    dependencies = Column(JSON, default=list)
    
    exit_code = Column(Integer, nullable=True)
    stdout = Column(Text, nullable=True)
    stderr = Column(Text, nullable=True)
    duration_ms = Column(Float, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    retries = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    timeout_seconds = Column(Integer, default=3600)
    
    metadata_ = Column("metadata", JSON, default=dict)
    
    agent = relationship("AgentModel", back_populates="tasks")
    workflow = relationship("WorkflowModel", back_populates="tasks")

class WorkflowModel(Base):
    __tablename__ = "workflows"
    
    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="pending")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    metadata_ = Column("metadata", JSON, default=dict)
    
    tasks = relationship("TaskModel", back_populates="workflow")
