from .base import BaseAgent
from ..database import Opportunity, OpportunityStatus, Position
from datetime import datetime
import json

class ComplianceAgent(BaseAgent):
    """
    The Risk Officer.
    Validates opportunities against business rules and risk limits.
    """
    
    def __init__(self, db, config):
        super().__init__("ComplianceOfficer", db)
        self.max_asset_exposure = 0.20  # Max 20% of portfolio in one asset
        self.min_cash_buffer = 100000   # Always keep $100k ARS liquid
        
    def run(self):
        """
        Review DETECTED opportunities.
        """
        pending_opps = self.db.query(Opportunity).filter(
            Opportunity.status == OpportunityStatus.DETECTED
        ).all()
        
        reviewed_count = 0
        
        for opp in pending_opps:
            decision, reason = self._evaluate_risk(opp)
            
            if decision == "APPROVE":
                opp.status = OpportunityStatus.APPROVED
                action = "APPROVE_RISK"
            else:
                opp.status = OpportunityStatus.REJECTED
                action = "REJECT_RISK"
                
            self.log_decision(
                action,
                reason,
                related_id=opp.id,
                context={"ticker": opp.ticker, "signal": opp.signal}
            )
            reviewed_count += 1
            
        self.db.commit()
        return reviewed_count

    def _evaluate_risk(self, opp: Opportunity):
        """
        Apply hard business rules.
        """
        # Rule 1: Always approve SELLs (risk reduction)
        if opp.signal == "SELL":
            return "APPROVE", "Selling reduces risk exposure."
            
        # Rule 2: Check Max Exposure for BUYs
        # (Simplified check: assuming we have position data in DB)
        position = self.db.query(Position).filter(Position.instrument == opp.ticker).first()
        if position:
            # Calculate current exposure (mock logic for now, should use total portfolio value)
            current_value = position.current_value
            # If > threshold, REJECT
            # For MVP, let's just say if we have > 10 units, we stop buying
            if position.quantity > 100: 
                return "REJECT", f"Exposure limit reached for {opp.ticker} (>100 units)."
        
        # Rule 3: Quality Check
        if opp.score < 70:
            return "REJECT", f"Opportunity score {opp.score} below quality threshold (70)."
            
        return "APPROVE", "Passed all risk checks."
