"""
Business logic calculations for P&L, MEP comparison, and risk metrics.
"""

from datetime import datetime
from typing import Dict, List, Optional


class PortfolioCalculator:
    """Handles all portfolio calculations and risk metrics"""
    
    def __init__(self, config: dict):
        self.config = config
        self.learning_capital = config['capital']['learning']
        self.max_individual_loss = config['risk_limits']['max_individual_loss_percent']
        self.max_learning_loss = config['risk_limits']['max_learning_capital_loss_percent']
    
    def calculate_position_pnl(
        self, 
        avg_buy_price: float, 
        current_price: float, 
        quantity: int
    ) -> Dict[str, float]:
        """
        Calculate P&L for a position.
        
        Returns:
            dict with pnl_pesos, pnl_percent
        """
        pnl_pesos = (current_price - avg_buy_price) * quantity
        pnl_percent = ((current_price - avg_buy_price) / avg_buy_price) * 100 if avg_buy_price > 0 else 0
        
        return {
            "pnl_pesos": round(pnl_pesos, 2),
            "pnl_percent": round(pnl_percent, 2),
            "current_value": round(current_price * quantity, 2)
        }
    
    def calculate_mep_comparison(
        self,
        invested_pesos: float,
        current_value_pesos: float,
        buy_date: datetime,
        mep_buy: float,
        mep_current: float
    ) -> Dict[str, float]:
        """
        Compare investment result vs. if user had bought MEP instead.
        
        Args:
            invested_pesos: Amount initially invested
            current_value_pesos: Current value of investment
            buy_date: When investment was made
            mep_buy: MEP price at buy_date
            mep_current: Current MEP price
        
        Returns:
            dict with comparison metrics
        """
        # What user has now
        actual_pnl = current_value_pesos - invested_pesos
        actual_return_percent = (actual_pnl / invested_pesos) * 100 if invested_pesos > 0 else 0
        
        # What user would have if they'd done MEP
        usd_if_mep = invested_pesos / mep_buy
        pesos_if_mep = usd_if_mep * mep_current
        mep_pnl = pesos_if_mep - invested_pesos
        mep_return_percent = (mep_pnl / invested_pesos) * 100 if invested_pesos > 0 else 0
        
        # Difference
        outperformance = actual_pnl - mep_pnl
        outperformance_percent = actual_return_percent - mep_return_percent
        
        return {
            "actual_pnl": round(actual_pnl, 2),
            "actual_return_percent": round(actual_return_percent, 2),
            "mep_pnl": round(mep_pnl, 2),
            "mep_return_percent": round(mep_return_percent, 2),
            "outperformance": round(outperformance, 2),
            "outperformance_percent": round(outperformance_percent, 2),
            "beating_mep": outperformance > 0
        }
    
    def check_risk_limits(
        self, 
        position_pnl_percent: float,
        total_learning_pnl: float
    ) -> List[Dict]:
        """
        Check if any risk limits are breached.
        
        Returns:
            List of alerts if limits breached
        """
        alerts = []
        
        # Individual position loss check
        if position_pnl_percent < 0 and abs(position_pnl_percent) >= self.max_individual_loss:
            alerts.append({
                "type": "LOSS_WARNING",
                "severity": "HIGH" if abs(position_pnl_percent) >= 15 else "MEDIUM",
                "message": f"⚠️ Posición con pérdida de {abs(position_pnl_percent):.2f}% (límite: {self.max_individual_loss}%)"
            })
        
        # Learning capital total loss check
        learning_loss_percent = (abs(total_learning_pnl) / self.learning_capital) * 100
        if total_learning_pnl < 0 and learning_loss_percent >= self.max_learning_loss:
            alerts.append({
                "type": "LOSS_WARNING",
                "severity": "CRITICAL",
                "message": f"🚨 Capital de aprendizaje con pérdida de {learning_loss_percent:.2f}% (límite: {self.max_learning_loss}%)"
            })
        
        return alerts
    
    def calculate_portfolio_summary(self, positions: List[Dict]) -> Dict:
        """
        Calculate overall portfolio metrics.
        
        Args:
            positions: List of position dicts with current values
        
        Returns:
            Summary dict with aggregated metrics
        """
        total_invested = sum(p.get('total_invested', 0) for p in positions)
        total_current_value = sum(p.get('current_value', 0) for p in positions)
        total_pnl = total_current_value - total_invested
        total_pnl_percent = (total_pnl / total_invested * 100) if total_invested > 0 else 0
        
        # Count positions by type
        by_type = {}
        for p in positions:
            inst_type = p.get('instrument_type', 'UNKNOWN')
            if inst_type not in by_type:
                by_type[inst_type] = {'count': 0, 'value': 0}
            by_type[inst_type]['count'] += 1
            by_type[inst_type]['value'] += p.get('current_value', 0)
        
        return {
            "total_positions": len(positions),
            "total_invested": round(total_invested, 2),
            "total_current_value": round(total_current_value, 2),
            "total_pnl": round(total_pnl, 2),
            "total_pnl_percent": round(total_pnl_percent, 2),
            "composition": by_type
        }
    
    def calculate_average_buy_price(self, operations: List[Dict]) -> float:
        """
        Calculate weighted average buy price from multiple operations.
        
        Args:
            operations: List of BUY operations for same instrument
        
        Returns:
            Weighted average price
        """
        total_cost = sum(op['total_cost'] for op in operations)
        total_quantity = sum(op['quantity'] for op in operations)
        
        return total_cost / total_quantity if total_quantity > 0 else 0
