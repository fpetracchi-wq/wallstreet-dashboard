"""
Alert system for risk management and opportunity detection.
Triggers warnings based on configured rules.
"""

from typing import List, Dict
from datetime import datetime
from database import Alert, AlertType, AlertSeverity


class AlertEngine:
    """Generate and manage alerts based on portfolio state"""
    
    def __init__(self, config: dict):
        self.config = config
        self.max_individual_loss = config['risk_limits']['max_individual_loss_percent']
        self.max_learning_loss = config['risk_limits']['max_learning_capital_loss_percent']
        self.learning_capital = config['capital']['learning']
    
    def check_position_alerts(self, position: Dict) -> List[Dict]:
        """
        Check if a position triggers any alerts.
        
        Args:
            position: Position dict with pnl_percent and other metrics
        
        Returns:
            List of alert dicts to create
        """
        alerts = []
        pnl_percent = position.get('pnl_percent', 0)
        instrument = position.get('instrument', 'Unknown')
        
        # Loss warning
        if pnl_percent < 0:
            loss = abs(pnl_percent)
            
            if loss >= self.max_individual_loss * 1.5:  # 15% loss
                alerts.append({
                    "alert_type": AlertType.LOSS_WARNING,
                    "severity": AlertSeverity.CRITICAL,
                    "message": f"🚨 PÉRDIDA CRÍTICA: {instrument} -{loss:.2f}% (límite {self.max_individual_loss}%)",
                    "related_position": instrument
                })
            
            elif loss >= self.max_individual_loss:  # 10% loss
                alerts.append({
                    "alert_type": AlertType.LOSS_WARNING,
                    "severity": AlertSeverity.HIGH,
                    "message": f"⚠️ Pérdida importante: {instrument} -{loss:.2f}% (alcanzó límite del {self.max_individual_loss}%)",
                    "related_position": instrument
                })
            
            elif loss >= self.max_individual_loss * 0.7:  # 7% loss
                alerts.append({
                    "alert_type": AlertType.LOSS_WARNING,
                    "severity": AlertSeverity.MEDIUM,
                    "message": f"⚡ Alerta: {instrument} -{loss:.2f}% (cerca del límite {self.max_individual_loss}%)",
                    "related_position": instrument
                })
        
        # MEP underperformance
        pnl_vs_mep = position.get('pnl_vs_mep', 0)
        if pnl_vs_mep and pnl_vs_mep < -5:  # Losing vs MEP by >5%
            alerts.append({
                "alert_type": AlertType.INFO,
                "severity": AlertSeverity.MEDIUM,
                "message": f"📊 {instrument} rindiendo {abs(pnl_vs_mep):.2f}% PEOR que MEP",
                "related_position": instrument
            })
        
        # Positive milestone
        if pnl_percent >= 10:
            alerts.append({
                "alert_type": AlertType.INFO,
                "severity": AlertSeverity.LOW,
                "message": f"🎯 {instrument} con ganancia de +{pnl_percent:.2f}% - Evaluar toma de utilidades",
                "related_position": instrument
            })
        
        return alerts
    
    def check_portfolio_alerts(self, portfolio_summary: Dict) -> List[Dict]:
        """
        Check portfolio-level alerts.
        
        Args:
            portfolio_summary: Aggregated portfolio metrics
        
        Returns:
            List of alert dicts
        """
        alerts = []
        total_pnl = portfolio_summary.get('total_pnl', 0)
        
        # Check if learning capital loss limit breached
        if total_pnl < 0:
            loss_amount = abs(total_pnl)
            loss_percent = (loss_amount / self.learning_capital) * 100
            
            if loss_percent >= self.max_learning_loss:
                alerts.append({
                    "alert_type": AlertType.LOSS_WARNING,
                    "severity": AlertSeverity.CRITICAL,
                    "message": f"🛑 LÍMITE ALCANZADO: Pérdida total ${loss_amount:,.0f} ({loss_percent:.2f}% del capital de aprendizaje). PAUSAR OPERACIONES.",
                    "related_position": None
                })
            
            elif loss_percent >= self.max_learning_loss * 0.75:  # 15% loss (75% of 20% limit)
                alerts.append({
                    "alert_type": AlertType.LOSS_WARNING,
                    "severity": AlertSeverity.HIGH,
                    "message": f"⚠️ Advertencia: Pérdida ${loss_amount:,.0f} ({loss_percent:.2f}%). Cerca del límite ({self.max_learning_loss}%)",
                    "related_position": None
                })
        
        return alerts
    
    def generate_opportunity_alert(self, instrument: str, reason: str) -> Dict:
        """
        Generate an opportunity alert (would be triggered by analysis).
        
        Args:
            instrument: Ticker
            reason: Explanation of opportunity
        
        Returns:
            Alert dict
        """
        return {
            "alert_type": AlertType.OPPORTUNITY,
            "severity": AlertSeverity.MEDIUM,
            "message": f"💡 Oportunidad detectada en {instrument}: {reason}",
            "related_position": instrument
        }
