"""
Agent execution tracking model.
"""

from sqlalchemy import Column, String, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class AgentRun(BaseModel):
    """Autonomous agent execution history."""
    __tablename__ = "agent_runs"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    agent_type = Column(String(100), nullable=False)  # resume_analyzer, job_matcher, apply_agent, followup_agent
    started_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="running", nullable=False)  # running, completed, failed
    result_summary = Column(String(1000), nullable=True)
    error_message = Column(String(1000), nullable=True)

    # Relationships
    user = relationship("User", back_populates="agent_runs", lazy="selectin")

    # Indexes
    __table_args__ = (
        Index("ix_agent_runs_user_id", "user_id"),
        Index("ix_agent_runs_agent_type", "agent_type"),
        Index("ix_agent_runs_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<AgentRun(agent={self.agent_type}, status={self.status})>"
