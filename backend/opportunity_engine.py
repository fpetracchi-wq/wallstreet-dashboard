"""
Opportunity Detection Engine
Scans market and portfolio for trading opportunities in Argentine market.
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from database import Position
from iol_client import IOLClient
from ai_assistant import AIAssistant
import json


class OpportunityType:
    """Types of opportunities"""
    TAKE_PROFIT = "take_profit"  # Tomar utilidades
    STOP_LOSS = "stop_loss"  # Cortar pérdidas
    REBALANCE = "rebalance"  # Rebalancear portfolio
    LECAP = "lecap"  # LECAP con buen rendimiento
    BONO_CER = "bono_cer"  # Bono CER
    ARBITRAGE = "arbitrage"  # Arbitraje MEP vs instrumento
    MOMENTUM = "momentum"  # Momentum alcista/bajista
    UNDERPERFORMER = "underperformer"  # Posición bajo rendimiento
    MARKET_EVENT = "market_event"  # Evento de mercado
    
    # Aggressive / High Risk
    CALL_OPTION = "call_option"  # Oportunidad en Opciones (Call)
    KNIFE_CATCH = "knife_catch"  # Rebote técnico (Cazar cuchillos)
    AGGRESSIVE_MOMENTUM = "aggressive_momentum"  # Momentum Cripto/Tech


class OpportunityEngine:
    """Detects trading and investment opportunities"""
    
    def __init__(self, config: dict, iol_client: IOLClient = None, ai_assistant: AIAssistant = None):
        self.config = config
        self.iol_client = iol_client
        self.ai_assistant = ai_assistant
    
    async def scan_all_opportunities(self, db: Session, mep_price: float, skip_ai: bool = False) -> List[Dict]:
        """
        Scan for all types of opportunities.
        
        Args:
            skip_ai: If True, skip AI scoring for faster response
        
        Returns:
            List of opportunities with scores and details
        """
        opportunities = []
        
        # 1. Portfolio opportunities (from current positions)
        portfolio_opps = await self.scan_portfolio_opportunities(db, mep_price)
        opportunities.extend(portfolio_opps)
        
        # 2. Market opportunities (LECAPs, bonds, etc.)
        if self.iol_client:
            market_opps = await self.scan_market_opportunities(mep_price)
            opportunities.extend(market_opps)
            
            # 2b. Aggressive Opportunities (Shark Mode)
            aggressive_opps = await self.scan_aggressive_opportunities()
            opportunities.extend(aggressive_opps)
        
        # Sort by base score first
        opportunities.sort(key=lambda x: x.get('score', 0), reverse=True)
        
        # MIX-IN STRATEGY: Interleave Portfolio and Market opportunities
        # This prevents portfolio winners (score 99) from hiding all market new entries
        portfolio_actions = [o for o in opportunities if o['type'] in [OpportunityType.TAKE_PROFIT, OpportunityType.STOP_LOSS, OpportunityType.UNDERPERFORMER]]
        market_actions = [o for o in opportunities if o['type'] not in [OpportunityType.TAKE_PROFIT, OpportunityType.STOP_LOSS, OpportunityType.UNDERPERFORMER]]
        
        final_opportunities = []
        p_idx, m_idx = 0, 0
        
        # Mix: 2 portfolio -> 2 market -> repeat
        while len(final_opportunities) < 20 and (p_idx < len(portfolio_actions) or m_idx < len(market_actions)):
            # Add up to 2 portfolio actions
            for _ in range(2):
                if p_idx < len(portfolio_actions):
                    final_opportunities.append(portfolio_actions[p_idx])
                    p_idx += 1
            
            # Add up to 2 market actions
            for _ in range(2):
                if m_idx < len(market_actions):
                    final_opportunities.append(market_actions[m_idx])
                    m_idx += 1
        
        # 3. Score Top 8 of this MIXED list with AI
        if self.ai_assistant and not skip_ai:
            final_opportunities = await self.score_opportunities_with_ai(
                final_opportunities[:8],
                db, 
                mep_price
            ) + final_opportunities[8:]

        return final_opportunities
    
    async def scan_portfolio_opportunities(self, db: Session, mep_price: float) -> List[Dict]:
        """Scan current portfolio for opportunities"""
        opportunities = []
        positions = db.query(Position).all()
        
        for position in positions:
            # Take profit opportunities
            if position.pnl_percent > 100:  # >100% ganancia
                opportunities.append({
                    "type": OpportunityType.TAKE_PROFIT,
                    "ticker": position.instrument,
                    "title": f"Tomar utilidades en {position.instrument}",
                    "description": f"Ganancia excepcional de {position.pnl_percent:.1f}% (${position.pnl_pesos:,.0f}). Considerar vender 50% para asegurar ganancias.",
                    "action": f"SELL 50% ({position.quantity/2:.0f} unidades)",
                    "execution_tip": "✅ Ejecutar a 'Precio Mercado' para venta inmediata.",
                    "current_price": position.current_price,
                    "target_price": None,
                    "estimated_impact": position.pnl_pesos / 2,  # Mitad de la ganancia
                    "priority": "HIGH",
                    "score": 85 + min(position.pnl_percent / 10, 15),  # 85-100 score
                    "data": {
                        "pnl_percent": position.pnl_percent,
                        "pnl_pesos": position.pnl_pesos,
                        "quantity": position.quantity,
                        "avg_buy_price": position.avg_buy_price
                    }
                })
            
            elif position.pnl_percent > 50:  # 50-100% ganancia
                opportunities.append({
                    "type": OpportunityType.TAKE_PROFIT,
                    "ticker": position.instrument,
                    "title": f"Considerar tomar utilidades en {position.instrument}",
                    "description": f"Ganancia sólida de {position.pnl_percent:.1f}%. Evaluar si llegó a target.",
                    "action": f"SELL 30-50%",
                    "execution_tip": "⚖️ Precio Límite (al precio punta compra) para asegurar valor.",
                    "current_price": position.current_price,
                    "target_price": None,
                    "estimated_impact": position.pnl_pesos * 0.4,
                    "priority": "MEDIUM",
                    "score": 65 + min(position.pnl_percent / 5, 20),
                    "data": {
                        "pnl_percent": position.pnl_percent,
                        "pnl_pesos": position.pnl_pesos,
                        "quantity": position.quantity
                    }
                })
            
            # Stop loss / underperformers
            if position.pnl_percent < -5:  # Pérdida >5%
                opportunities.append({
                    "type": OpportunityType.STOP_LOSS,
                    "ticker": position.instrument,
                    "title": f"Revisar {position.instrument} en pérdida",
                    "description": f"Pérdida de {position.pnl_percent:.1f}% (-${abs(position.pnl_pesos):,.0f}). Evaluar si hay razón fundamental para mantener.",
                    "action": f"SELL o HOLD con stop loss a -{self.config['risk_limits']['max_individual_loss_percent']}%",
                    "execution_tip": "🚨 Ejecutar a 'Precio Mercado'. Prioridad: Salir YA.",
                    "current_price": position.current_price,
                    "target_price": position.avg_buy_price * 0.9,  # -10% stop
                    "estimated_impact": position.pnl_pesos,  # Pérdida actual
                    "priority": "HIGH" if position.pnl_percent < -10 else "MEDIUM",
                    "score": 70 if position.pnl_percent < -10 else 50,
                    "data": {
                        "pnl_percent": position.pnl_percent,
                        "pnl_pesos": position.pnl_pesos,
                        "days_held": (datetime.now() - position.last_updated).days if position.last_updated else 0
                    }
                })
            
            # Underperformers (ganancia muy baja en mucho tiempo)
            if 0 < position.pnl_percent < 10:
                days_held = (datetime.now() - position.last_updated).days if position.last_updated else 0
                if days_held > 60:  # Más de 2 meses
                    opportunities.append({
                        "type": OpportunityType.UNDERPERFORMER,
                        "ticker": position.instrument,
                        "title": f"{position.instrument} bajo rendimiento",
                        "description": f"Solo {position.pnl_percent:.1f}% en {days_held} días. Rinde menos que MEP o caución.",
                        "action": f"SELL y rotar a mejor oportunidad",
                    "execution_tip": "🐌 Precio Límite. Sin apuro.",
                        "current_price": position.current_price,
                        "target_price": None,
                        "estimated_impact": position.current_value,  # Capital liberado
                        "priority": "LOW",
                        "score": 40,
                        "data": {
                            "days_held": days_held,
                            "pnl_percent": position.pnl_percent,
                            "current_value": position.current_value
                        }
                    })
        
        return opportunities

    async def scan_aggressive_opportunities(self) -> List[Dict]:
        """Scan for high risk / rewarding opportunities (Shark Mode)"""
        opportunities = []
        if not self.iol_client:
            return opportunities
            
        try:
            # 1. SEARCH FOR OPTION PLAYS (AGGRESSIVE CALLS)
            # We look for underlying assets (GGAL, YPF, PAMP) breaking out
            merval = self.iol_client.get_market_panel(market="bCBA", panel="Merval")
            target_options = ['GGAL', 'YPFD', 'PAMP', 'BMA']
            
            for stock in merval:
                symbol = stock.get('simbolo')
                if symbol in target_options:
                    var = stock.get('variacionPorcentual', 0)
                    vol = stock.get('cantidadOperaciones', 0)
                    precio = stock.get('ultimoPrecio', 0)
                    
                    if var > 1.5 and vol > 200: # RELAXED: > 1.5% is enough for calls
                        opportunities.append({
                            "type": OpportunityType.CALL_OPTION,
                            "ticker": f"{symbol} CALLS",
                            "title": f"🚀 Posibles Calls en {symbol}",
                            "description": f"Acción activándose (+{var:.1f}%). Buen momento para especular con lotes.",
                            "action": "Buscar Calls OTM (+5%)",
                            "execution_tip": "⚡ Precio Límite SIEMPRE. Spread muy alto.",
                            "current_price": precio,
                            "estimated_impact": None,
                            "priority": "HIGH",
                            "score": 88 + min(var, 9),
                            "data": {"variacion": var, "volumen": vol, "strategy": "BULL_CALL"}
                        })

            # 2. KNIFE CATCHING (REBOUNDS)
            # Look for CEDEARs crashing (> 3% drop - relaxed)
            cedears = self.iol_client.get_market_panel(market="bCBA", panel="CEDEARS")
            
            for cedear in cedears[:30]: # Check top liquid ones
                var = cedear.get('variacionPorcentual', 0)
                symbol = cedear.get('simbolo')
                vol = cedear.get('cantidadOperaciones', 0)
                
                if var < -3.0 and vol > 100: # RELAXED: > 3% drop
                    opportunities.append({
                        "type": OpportunityType.KNIFE_CATCH,
                        "ticker": symbol,
                        "title": f"🔪 Cuchillo en {symbol} ({var:.1f}%)",
                        "description": f"Corrección fuerte intradiaria. Monitorear para rebote corto.",
                        "action": "Scalping Long (Rebote)",
                        "execution_tip": "🔪 Precio Límite Escalado (No entrar de una).",
                        "current_price": cedear.get('ultimoPrecio'),
                        "estimated_impact": None,
                        "priority": "HIGH",
                        "score": 85,
                        "data": {"variacion": var, "volumen": vol, "strategy": "MEAN_REVERSION"}
                    })

            # 3. CRYPTO/TECH MOMENTUM
            # Specific watch list
            crypto_watch = ['MSTR', 'COIN', 'NVDA', 'TSLA', 'GLOB', 'MELI']
            
            for cedear in cedears:
                symbol = cedear.get('simbolo')
                if symbol in crypto_watch:
                    var = cedear.get('variacionPorcentual', 0)
                    if var > 2.5: # RELAXED: > 2.5% move
                        opportunities.append({
                            "type": OpportunityType.AGGRESSIVE_MOMENTUM,
                            "ticker": symbol,
                            "title": f"⚡ {symbol} despertando",
                            "description": f"Movimiento de {var:.1f}% en sector clave. Posible inicio de inercia.",
                            "action": "Follow the Trend",
                            "execution_tip": "🚀 Precio Límite. Entrada rápida.",
                            "current_price": cedear.get('ultimoPrecio'),
                            "estimated_impact": None,
                            "priority": "HIGH",
                            "score": 88 + min(var, 10),
                            "data": {"variacion": var, "strategy": "MOMENTUM_BREAKOUT"}
                        })
                        
        except Exception as e:
            print(f"⚠️ Error scanning aggressive opps: {str(e)}")
            
        return opportunities
    
    async def scan_market_opportunities(self, mep_price: float) -> List[Dict]:
        """Scan market for new opportunities (LECAPs, bonds, etc.)"""
        opportunities = []
        
        if not self.iol_client:
            return opportunities
        
        try:
            # Get BONOS panel from IOL (includes many fixed income)
            lecaps = self.iol_client.get_market_panel(market="bCBA", panel="BONOS")
            
            for lecap in lecaps[:10]:  # Top 10 LECAPs
                ticker = lecap.get('simbolo', '')
                precio = lecap.get('ultimoPrecio', 0)
                
                # Estimate TIR (simplified - would need maturity date for real calc)
                # For now, use variation as proxy
                variacion = lecap.get('variacionPorcentual', 0)
                
                if variacion > 0.5:  # RELAXED: Any positive move > 0.5%
                    opportunities.append({
                        "type": OpportunityType.LECAP,
                        "ticker": ticker,
                        "title": f"Oportunidad en Renta Fija: {ticker}",
                        "description": f"Rendimiento positivo hoy (+{variacion:.1f}%). Alternativa a la liquidez.",
                        "action": f"COMPRAR para tasa fija",
                        "execution_tip": "🛡️ Precio Límite (Punta Vendedora).",
                        "current_price": precio,
                        "target_price": None,
                        "estimated_impact": None,
                        "priority": "MEDIUM",
                        "score": 75 + min(variacion * 5, 20), # BOOSTED SCORE for LECAPS
                        "data": {
                            "variacion": variacion,
                            "precio": precio
                        }
                    })
            
            # Scan CEDEARs with high volume / momentum
            cedears = self.iol_client.get_market_panel(market="bCBA", panel="CEDEARS")
            
            for cedear in cedears[:20]:  # Top 20 CEDEARs
                ticker = cedear.get('simbolo', '')
                variacion = cedear.get('variacionPorcentual', 0)
                volumen = cedear.get('cantidadOperaciones', 0)
                
                # Momentum up (Relaxed to > 2.0%)
                if variacion > 2.0 and volumen > 50:
                    opportunities.append({
                        "type": OpportunityType.MOMENTUM,
                        "ticker": ticker,
                        "title": f"Tendencia alcista en {ticker}",
                        "description": f"Subiendo {variacion:.1f}% con volumen. Posible inicio de trend.",
                        "action": f"WATCH o comprar",
                        "execution_tip": "🌊 Precio Límite. No pagar de más.",
                        "current_price": cedear.get('ultimoPrecio', 0),
                        "target_price": None,
                        "estimated_impact": None,
                        "priority": "MEDIUM",
                        "score": 80 + min(variacion * 3, 15),  # BOOSTED SCORE: Base 80 to compete with portfolio
                        "data": {
                            "variacion": variacion,
                            "volumen": volumen
                        }
                    })
                
                # Dip opportunity (Relaxed to < -2.0%)
                elif variacion < -2.0 and volumen > 50:
                    opportunities.append({
                        "type": OpportunityType.MOMENTUM,
                        "ticker": ticker,
                        "title": f"Corrección en {ticker}",
                        "description": f"Bajó {variacion:.1f}%. Oportunidad de entrada si te gusta la empresa.",
                        "action": f"WATCH para piso",
                        "execution_tip": "⏳ Esperar piso. Precio Límite.",
                        "current_price": cedear.get('ultimoPrecio', 0),
                        "target_price": None,
                        "estimated_impact": None,
                        "priority": "LOW",
                        "score": 45,
                        "data": {
                            "variacion": variacion,
                            "volumen": volumen
                        }
                    })
        
        except Exception as e:
            print(f"⚠️ Error scanning market: {str(e)}")
        
        return opportunities
    
    async def score_opportunities_with_ai(
        self, 
        opportunities: List[Dict], 
        db: Session,
        mep_price: float
    ) -> List[Dict]:
        """Use AI to score and enhance opportunities"""
        
        if not self.ai_assistant:
            return opportunities
        
        # Get portfolio context
        positions = db.query(Position).all()
        portfolio_context = {
            "positions": [
                {
                    "ticker": p.instrument,
                    "pnl_percent": p.pnl_percent,
                    "value": p.current_value
                }
                for p in positions
            ],
            "total_value": sum(p.current_value for p in positions),
            "mep_price": mep_price
        }
        
        # Ask AI to score top opportunities
        top_opps = opportunities[:10]  # Top 10 for AI analysis
        
        for opp in top_opps:
            try:
                prompt = f"""Como analista financiero personal para un inversor NO experto en Argentina, analizá esta oportunidad.
Usá lenguaje claro, simple y "masticado". Evita jerga técnica sin explicar.
Tu objetivo es dar seguridad y claridad sobre qué hacer y por qué.

OPORTUNIDAD DETECTADA:
- Tipo: {opp['type']}
- Activo: {opp.get('ticker', 'N/A')} ({opp['title']})
- Situación: {opp['description']}
- Acción sugerida por sistema: {opp['action']}

CONTEXTO DEL USUARIO:
- MEP: ${mep_price:,.2f}
- Tiene {len(positions)} posiciones abiertas
- Valor total: ${portfolio_context['total_value']:,.0f}

RESPONDÉ EN JSON con este formato exacto:
{{
    "score": 85,  // 0-100 qué tan recomendada es
    "rating": "ALTA PRIORIDAD",
    "risks": ["riesgo simple 1", "riesgo simple 2"],
    "analysis": {{
        "why": "Explicación simple de por qué conviene hacer esto AHORA. Ej: 'Ya ganaste mucho, mejor asegurar esa plata en el bolsillo'.",
        "what_if_hold": "Qué pasa si NO hace nada. Ej: 'Si la acción baja, perdés la ganancia que ya tenés acumulada'.",
        "strategy_next": "Recomendación concreta de qué hacer con la plata resultante (ej: LECAP, Dólar MEP, u otra acción conservadora)."
    }},
    "reason": "Resumen de 1 línea para el título"
}}"""

                # Get AI response
                response = self.ai_assistant.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "Sos un asesor financiero argentino experto que explica simple y claro."},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.4, # Slightly higher for more natural explanation
                    max_tokens=600
                )
                
                ai_analysis = json.loads(response.choices[0].message.content)
                
                # Update opportunity with AI insights
                opp['ai_score'] = ai_analysis.get('score', opp.get('score', 50))
                opp['rating'] = ai_analysis.get('rating', 'NORMAL')
                opp['risks'] = ai_analysis.get('risks', [])
                opp['ai_reason'] = ai_analysis.get('reason', '')
                opp['analysis'] = ai_analysis.get('analysis', {
                    "why": "Análisis no disponible",
                    "what_if_hold": "Análisis no disponible",
                    "strategy_next": "Consultar asesor"
                })
                
                # Use AI score as final score
                opp['score'] = opp['ai_score']
                
            except Exception as e:
                print(f"⚠️ AI scoring failed for {opp.get('ticker')}: {str(e)}")
                # Keep original score
        
        return opportunities


# Test module
if __name__ == "__main__":
    print("Opportunity Engine loaded")
