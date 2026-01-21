import logging
from sqlalchemy.orm import Session
from datetime import datetime
import json
from ..database import DecisionLog

class BaseAgent:
    """
    Abstract base class for all Wallstreet agents.
    Enforces audit logging and standardized structure.
    """
    
    def __init__(self, name: str, db: Session):
        self.name = name
        self.db = db
        self.logger = logging.getLogger(f"Agent.{name}")
        
    def log_decision(self, action: str, reasoning: str, related_id: str = None, context: dict = None):
        """
        Critical: Every significant state change MUST be logged here.
        """
        log_entry = DecisionLog(
            agent_name=self.name,
            action=action,
            reasoning=reasoning,
            related_id=related_id,
            context_snapshot=json.dumps(context) if context else None
        )
        self.db.add(log_entry)
        self.db.commit()
        self.logger.info(f"DECISION: {action} - {reasoning}")
        return log_entry
        
    def run(self):
        """Main execution loop/step for the agent."""
        raise NotImplementedError("Every agent must implement run()")
