"""
Agent registry for discovery-capable scraping agents.
"""

from __future__ import annotations

from app.agents.base_agent import BaseAgent

# Import modules for subclass registration side-effects.
from app.agents.indeed_agent import IndeedAgent  # noqa: F401
from app.agents.internshala_agent import InternshalaAgent  # noqa: F401
from app.agents.linkedin_agent import LinkedInAgent  # noqa: F401
from app.agents.naukri_agent import NaukriAgent  # noqa: F401


def get_all_agents() -> list[BaseAgent]:
    """Auto-register and return all discovery agent instances."""
    agents: list[BaseAgent] = []
    for agent_cls in BaseAgent.__subclasses__():
        try:
            agents.append(agent_cls())
        except Exception:  # noqa: BLE001
            continue
    return agents
