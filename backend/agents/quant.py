from .base import BaseAgent
from ..database import Opportunity, OpportunityStatus
from datetime import datetime
import json

class QuantAgent(BaseAgent):
    """
    The Quant Analyst.
    Scans market data and generates trading signals.
    """
    
    def __init__(self, db, market_data_provider):
        super().__init__("TheQuant", db)
        self.market = market_data_provider
        
    async def run(self):
        """
        Scan market and generate opportunities.
        """
        self.logger.info("Starting market scan...")
        
        # 1. Get raw data (simulated or real from IOL via market_data_provider)
        # For this MVP, we analyze the current watchlist prices + MEP
        # In a real scenario, this would scan 50+ tickers
        
        # Mock logic for demonstration of Architecture (to be replaced by real algo)
        candidates = [
            {"ticker": "AAPL", "price": 18900, "rsi": 30},
            {"ticker": "KO", "price": 15000, "rsi": 75}
        ]
        
        generated_count = 0
        
        for cand in candidates:
            # Check if we already have an active (non-executed/failed) opportunity for this ticker
            existing = self.db.query(Opportunity).filter(
                Opportunity.ticker == cand['ticker'],
                Opportunity.status.in_([OpportunityStatus.DETECTED, OpportunityStatus.APPROVED])
            ).first()
            
            if existing:
                continue
                
            signal = None
            rationale = ""
            score = 0
            
            # Simple Algo Logic
            if cand['rsi'] < 30:
                signal = "BUY"
                score = 85
                rationale = f"Oversold condition (RSI {cand['rsi']}). Tech support at recent low."
            elif cand['rsi'] > 70:
                signal = "SELL"
                score = 80
                rationale = f"Overbought condition (RSI {cand['rsi']}). Profit taking zone."
            
            if signal:
                opp = Opportunity(
                    source=self.name,
                    ticker=cand['ticker'],
                    signal=signal,
                    score=score,
                    rationale=json.dumps({"technical": rationale, "indicators": cand}),
                    status=OpportunityStatus.DETECTED
                )
                self.db.add(opp)
                generated_count += 1
                
                # Audit the creation of the idea
                self.log_decision(
                    "DETECT_OPPORTUNITY",
                    f"Generated {signal} signal for {cand['ticker']} based on RSI.",
                    related_id=str(opp.id),
                    context=cand
                )
        
        self.db.commit()
        return generated_count
