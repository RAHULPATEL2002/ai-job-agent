"""Agents package."""

from app.agents.base_agent import BaseAgent
from app.agents.auto_apply_agent import AutoApplyAgent
from app.agents.indeed_agent import IndeedAgent
from app.agents.internshala_agent import InternshalaAgent
from app.agents.job_discovery_agent import JobDiscoveryAgent
from app.agents.linkedin_agent import LinkedInAgent
from app.agents.naukri_agent import NaukriAgent
from app.agents.registry import get_all_agents

__all__ = [
    "BaseAgent",
    "JobDiscoveryAgent",
    "AutoApplyAgent",
    "LinkedInAgent",
    "IndeedAgent",
    "InternshalaAgent",
    "NaukriAgent",
    "get_all_agents",
]
