"""
AI Analysis integration using OpenAI GPT-4 for intelligent financial assistance.
Provides contextual recommendations based on portfolio state and market data.
"""

from typing import Dict, Optional
from datetime import datetime
import json
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class AIAssistant:
    """Provides AI-powered analysis using OpenAI GPT-4"""
    
    def __init__(self, config: dict):
        self.config = config
        self.conservative_profile = True
        
        # Initialize OpenAI client
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
        
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o-mini"  # Fast and cost-effective
        
        # System prompt for the AI assistant
        self.system_prompt = """Sos "Wallstreet", un asistente de IA especializado en análisis bursátil del mercado argentino.

PERFIL DEL USUARIO:
- Argentino operando en pesos
- Experiencia: principiante/intermedio
- Enfoque: conservador, prioriza preservación de capital
- Instrumentos: CEDEARs, LECAPs, bonos argentinos, ONs
- Benchmark: Dólar MEP (siempre comparar contra dolarizar)

TU ROL:
- Analista objetivo, NO vendedor
- Detectar condiciones de entrada/salida, NO predecir precios
- Alertar sobre riesgos reales (liquidez, riesgo país, timing)
- Separar narrativa de datos verificables
- Rechazar ruido de mercado y euforia

REGLAS DURAS:
1. NO predecir precios ("subirá", "bajará")
2. NO usar euforia ("oportunidad única", "no te la pierdas")
3. Si falta información crítica, listar qué necesitás
4. Si no hay acción clara, decir "no hay acción" 
5. SIEMPRE comparar vs MEP
6. SIEMPRE mencionar riesgos específicos

FORMATO DE RESPUESTA:
- Directo, profesional, sin marketing
- Tablas para comparaciones
- Cerrar con "Estado actual y próximos pasos posibles"

CONTEXTO ARGENTINO:
- Inflación ~25% mensual (2025-2026)
- Riesgo país alto (600-1200 puntos)
- Volatilidad cambiaria permanente
- MEP = benchmark universal (preservación de valor)"""
    
    def analyze_pre_operation(
        self,
        instrument: str,
        instrument_type: str,
        operation_type: str,
        quantity: int,
        price: float,
        current_mep: float,
        current_positions: list
    ) -> Dict:
        """
        Analyze operation using GPT-4 before execution.
        """
        total_cost = quantity * price
        usd_equivalent = total_cost / current_mep if current_mep > 0 else 0
        
        # Calculate exposure
        total_invested = sum(p.get('current_value', 0) for p in current_positions)
        new_total = total_invested + total_cost
        learning_capital = self.config['capital']['learning']
        exposure_percent = (new_total / learning_capital) * 100
        
        # Build context for AI
        prompt = f"""Analizar operación propuesta:

OPERACIÓN:
- Instrumento: {instrument} ({instrument_type})
- Tipo: {operation_type}
- Cantidad: {quantity} unidades
- Precio unitario: ${price:,.2f}
- Costo total: ${total_cost:,.2f}

CONTEXTO DEL PORTFOLIO:
- Posiciones actuales: {len(current_positions)}
- Total invertido actual: ${total_invested:,.2f}
- Nuevo total si se ejecuta: ${new_total:,.2f}
- Exposición: {exposure_percent:.1f}% del capital de aprendizaje (${learning_capital:,.0f})

MEP ACTUAL: ${current_mep:,.2f}
- Equivalente USD: USD {usd_equivalent:.2f}

CAPITAL DEL USUARIO:
- Aprendizaje: ${self.config['capital']['learning']:,.0f}
- Preservación (MEP): ${self.config['capital']['preservation']:,.0f}
- Liquidez: ${self.config['capital']['liquidity']:,.0f}

LÍMITES DE RIESGO:
- Pérdida máxima individual: {self.config['risk_limits']['max_individual_loss_percent']}%
- Pérdida máxima total: {self.config['risk_limits']['max_learning_capital_loss_percent']}%

ANÁLISIS REQUERIDO:
1. Riesgos específicos de este instrumento y monto
2. Recomendación: OPERAR / NO OPERAR / EVALUAR (con razón)
3. Nivel de confianza: ALTA / MEDIA / BAJA
4. Alternativa: ¿Qué hacer con esos ${total_cost:,.0f}?
5. Comparación vs MEP: ¿Vale el riesgo vs dolarizar?

Respondé en formato JSON con esta estructura:
{{
    "risks": [
        {{"level": "HIGH/MEDIUM/LOW", "issue": "descripción específica"}}
    ],
    "recommendation": {{
        "action": "OPERAR/NO OPERAR/EVALUAR",
        "reason": "explicación concisa",
        "confidence": "ALTA/MEDIA/BAJA"
    }},
    "alternative_mep": {{
        "action": "descripción alternativa",
        "rationale": "por qué considerarla"
    }}
}}"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=1000
            )
            
            ai_analysis = json.loads(response.choices[0].message.content)
            
            # Build final analysis
            analysis = {
                "operation": f"{operation_type} {quantity} {instrument}",
                "total_cost": round(total_cost, 2),
                "mep_equivalent_usd": round(usd_equivalent, 2),
                "exposure_percent": round(exposure_percent, 2),
                "risks": ai_analysis.get("risks", []),
                "recommendation": ai_analysis.get("recommendation", {}),
                "alternative_mep": ai_analysis.get("alternative_mep", {}),
                "timestamp": datetime.now().isoformat()
            }
            
            return analysis
            
        except Exception as e:
            # Fallback to basic analysis if AI fails
            return self._fallback_pre_analysis(
                instrument, total_cost, exposure_percent, usd_equivalent
            )
    
    def analyze_post_operation(
        self,
        operation: Dict,
        current_price: float,
        mep_at_buy:float,
        mep_now: float
    ) -> Dict:
        """
        Analyze closed operation using GPT-4.
        """
        buy_price = operation['price']
        quantity = operation['quantity']
        total_invested = operation.get('total_cost', buy_price * quantity)
        
        current_value = current_price * quantity
        pnl = current_value - total_invested
        pnl_percent = (pnl / total_invested) * 100 if total_invested > 0 else 0
        
        # MEP comparison
        usd_if_mep = total_invested / mep_at_buy if mep_at_buy > 0 else 0
        pesos_if_mep = usd_if_mep * mep_now
        mep_pnl = pesos_if_mep - total_invested
        outperformance = pnl - mep_pnl
        
        prompt = f"""Analizar resultado de operación:

OPERACIÓN:
- Instrumento: {operation['instrument']} ({operation.get('instrument_type', 'N/A')})
- Cantidad: {quantity}
- Precio compra: ${buy_price:,.2f}
- Precio actual: ${current_price:,.2f}
- Total invertido: ${total_invested:,.2f}

RESULTADO:
- Valor actual: ${current_value:,.2f}
- P&L: ${pnl:,.2f} ({pnl_percent:+.2f}%)

VS MEP:
- MEP en compra: ${mep_at_buy:,.2f}
- MEP ahora: ${mep_now:,.2f}
- Si hubiera dolarizado: ${pesos_if_mep:,.2f}
- P&L vs MEP: ${outperformance:,.2f}
- {'SUPERASTE' if outperformance > 0 else 'PERDISTE CONTRA'} MEP

LECCIONES A EXTRAER:
1. ¿Qué funcionó o no funcionó?
2. ¿Timing de entrada fue correcto?
3. ¿Era mejor alternativa vs MEP?
4. Si hay ganancia >10%, ¿tomar utilidades?
5. Si hay pérdida >5%, ¿qué falló?

Respondé en formato JSON:
{{
    "lessons": ["lección 1", "lección 2", ...],
    "verdict": "GANADOR/PERDEDOR con explicación breve"
}}"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=800
            )
            
            ai_analysis = json.loads(response.choices[0].message.content)
            
            analysis = {
                "operation": f"{operation.get('operation_type', 'N/A')} {quantity} {operation['instrument']}",
                "result": {
                    "pnl_pesos": round(pnl, 2),
                    "pnl_percent": round(pnl_percent, 2),
                    "current_value": round(current_value, 2)
                },
                "vs_mep": {
                    "mep_pnl": round(mep_pnl, 2),
                    "outperformance": round(outperformance, 2),
                    "beating_mep": outperformance > 0
                },
                "lessons": ai_analysis.get("lessons", []),
                "verdict": ai_analysis.get("verdict", ""),
                "timestamp": datetime.now().isoformat()
            }
            
            return analysis
            
        except Exception as e:
            return self._fallback_post_analysis(pnl, pnl_percent, outperformance)
    
    def chat_response(self, question: str, context: Dict) -> str:
        """
        Generate intelligent response using GPT-4.
        """
        prompt = f"""Usuario pregunta: "{question}"

CONTEXTO DEL PORTFOLIO:
- MEP actual: ${context.get('mep_price', 0):,.2f}
- Posiciones abiertas: {context.get('open_positions', 0)}
- Capital disponible: ${context.get('available_capital', 0):,.0f}
- P&L total: ${context.get('total_pnl', 0):,.0f}

POSICIONES ACTUALES:
{json.dumps(context.get('positions', []), indent=2, ensure_ascii=False)}

INSTRUCCIONES:
- Respondé la pregunta específica del usuario
- Usá los datos de SU portfolio
- Si pregunta sobre comprar/vender, da análisis objetivo
- Si es pregunta general, educá sobre el concepto
- Máximo 150 palabras, directo al punto
- SIEMPRE mencionar MEP como alternativa
"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            return f"Error al procesar tu pregunta: {str(e)}. Intentá de nuevo."
    
    def _fallback_pre_analysis(self, instrument, total_cost, exposure_percent, usd_equivalent):
        """Fallback analysis if OpenAI fails"""
        risks = []
        if exposure_percent > 50:
            risks.append({
                "level": "HIGH",
                "issue": f"Exposición {exposure_percent:.1f}% muy alta"
            })
        
        return {
            "operation": instrument,
            "total_cost": total_cost,
            "mep_equivalent_usd": usd_equivalent,
            "exposure_percent": exposure_percent,
            "risks": risks,
            "recommendation": {
                "action": "EVALUAR",
                "reason": "AI temporalmente no disponible. Revisar manualmente.",
                "confidence": "MEDIA"
            },
            "alternative_mep": {
                "action": f"Dolarizar USD {usd_equivalent:.0f}",
                "rationale": "Preservación sin riesgo"
            },
            "timestamp": datetime.now().isoformat()
        }
    
    def _fallback_post_analysis(self, pnl, pnl_percent, outperformance):
        """Fallback post-analysis"""
        lessons = []
        if pnl_percent < -5:
            lessons.append("Pérdida significativa. Revisar stop loss.")
        if outperformance < 0:
            lessons.append("Perdiste contra MEP. Evaluar si valió el riesgo.")
        
        return {
            "lessons": lessons if lessons else ["AI temporalmente no disponible"],
            "verdict": "Ver análisis manual",
            "timestamp": datetime.now().isoformat()
        }
