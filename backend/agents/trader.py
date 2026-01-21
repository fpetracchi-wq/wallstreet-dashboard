from .base import BaseAgent
from ..database import Opportunity, OpportunityStatus, Operation, OperationType, InstrumentType, OperationStatus
from datetime import datetime
import json

class TraderAgent(BaseAgent):
    """
    The Execution Trader.
    Takes APPROVED opportunities and executes them in the market.
    """
    
    def __init__(self, db, iol_client):
        super().__init__("TraderBot", db)
        self.iol = iol_client
        
    async def run(self):
        """
        Execute APPROVED opportunities.
        """
        approved_opps = self.db.query(Opportunity).filter(
            Opportunity.status == OpportunityStatus.APPROVED
        ).all()
        
        executed_count = 0
        
        for opp in approved_opps:
            try:
                # 1. Determine execution strategy (Market vs Limit)
                # For MVP, we assume Market Price (simulated)
                price = 100.0 # Mock price
                qty = 1       # Mock quantity
                
                # 2. Execute (Simulated for safety in this phase)
                # await self.iol.place_order(...) 
                
                # 3. Create Operation Record
                op = Operation(
                    instrument=opp.ticker,
                    instrument_type=InstrumentType.CEDEAR, # Defaulting for MVP
                    operation_type=OperationType.BUY if opp.signal == "BUY" else OperationType.SELL,
                    quantity=qty,
                    price=price,
                    total_cost=price * qty,
                    status=OperationStatus.CLOSED, # Assuming instant fill
                    notes=f"Auto-executed by TraderBot based on {opp.source}"
                )
                self.db.add(op)
                
                # 4. Update Opportunity Status
                opp.status = OpportunityStatus.EXECUTED
                opp.execution_id = op.id
                
                self.log_decision(
                    "EXECUTE_ORDER",
                    f"Placed {opp.signal} order for {qty} {opp.ticker} at ${price}",
                    related_id=opp.id
                )
                executed_count += 1
                
            except Exception as e:
                opp.status = OpportunityStatus.FAILED
                self.logger.error(f"Execution failed for {opp.ticker}: {e}")
                self.log_decision(
                    "EXECUTION_ERROR",
                    str(e),
                    related_id=opp.id
                )
        
        self.db.commit()
        return executed_count
