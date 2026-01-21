> ⚠️ **Estado del Proyecto**
>
> Este proyecto se encuentra en **fase experimental / laboratorio**.
> Varias funcionalidades (operaciones, ejecución, datos de mercado)
> funcionan actualmente en modo **simulado (paper / design)**.
>
> No opera con dinero real.

# 📊 Wallstreet Trading Dashboard

Sistema de análisis y seguimiento de operaciones bursátiles argentinas con asistencia de IA.

## 🚀 Inicio Rápido

### Windows

1. **Doble click en `start.bat`**
2. El dashboard se abrirá automáticamente en tu navegador
3. Listo para usar!

### Manual

```bash
# 1. Crear entorno virtual
python -m venv venv

# 2. Activar entorno
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Inicializar base de datos
cd backend
python init_db.py

# 5. Iniciar backend
python main.py

# 6. En otra terminal, iniciar frontend
cd frontend
python -m http.server 3000

# 7. Abrir navegador
http://localhost:3000
```

## 📁 Estructura

```
wallstreet-dashboard/
├── backend/                  # Servidor FastAPI
│   ├── main.py              # API REST principal
│   ├── database.py          # Modelos y ORM
│   ├── calculator.py        # Cálculos P&L y MEP
│   ├── market_data.py       # Fetching de cotizaciones
│   ├── alerts.py            # Sistema de alertas
│   ├── ai_assistant.py      # Análisis con IA
│   └── init_db.py           # Inicialización DB
├── frontend/                # Interface web
│   ├── index.html           # Dashboard principal
│   ├── styles.css           # Estilos premium
│   └── app.js               # Lógica frontend
├── backups/                 # Backups automáticos
├── config.json              # Configuración
├── requirements.txt         # Dependencias Python
└── start.bat               # Inicio automático
```

## 💰 Configuración de Capital

Editá `config.json` para ajustar tus montos:

```json
{
  "capital": {
    "total": 3000000,
    "learning": 900000,      // 30% para operar
    "preservation": 1500000, // 50% en MEP
    "liquidity": 600000      // 20% reserva
  },
  "risk_limits": {
    "max_individual_loss_percent": 10,
    "max_learning_capital_loss_percent": 20
  }
}
```

## 🎯 Funcionalidades

### ✅ Implementadas

- **Portfolio Tracking**: Seguimiento en tiempo real de posiciones abiertas
- **P&L Calculator**: Cálculo automático de ganancias/pérdidas
- **MEP Comparison**: Comparación vs alternativa de dolarizar
- **Alert System**: Alertas automáticas por pérdidas o oportunidades
- **Operations Log**: Historial completo de compras y ventas
- **AI Assistant**: Análisis pre-operación y consultas generales
- **Risk Management**: Límites configurables y warnings

### 📋 Próximamente

- Integración directa con IOL API
- Scraping automático de precios BYMA
- Gráficos históricos de rendimiento
- Exportación a Excel
- Notificaciones por email/Telegram

## 🔧 Uso del Dashboard

### Crear una Operación

1. Click en **"+ Nueva Operación"**
2. Completar datos:
   - Fecha y hora
   - Tipo (Compra/Venta)
   - Instrumento (CEDEAR, LECAP, BONO, etc.)
   - Ticker (ej: AAPL, S27F6)
   - Cantidad y precio
   - Comisión (opcional)
3. **Opcional**: Click en "Analizar con IA" antes de confirmar
4. Confirmar operación

### Actualizar Precios

**Automático**: Cada 60 segundos
**Manual**: Click en 🔄 en el header

### Consultar a la IA

Ejemplos de preguntas:

- "¿Compro AAPL ahora?"
- "¿Vendo mi posición en S27F6?"
- "¿Cómo voy vs MEP?"
- "¿Qué riesgos tengo?"

## ⚠️ Sistema de Alertas

El dashboard genera alertas automáticas cuando:

- **CRÍTICO**: Pérdida individual >15% o capital total >20%
- **ALTO**: Pérdida individual >10%
- **MEDIO**: Pérdida individual >7% o rendimiento <5% vs MEP
- **BAJO**: Ganancia >10% (sugerencia de toma de utilidades)

## 🛠️ Troubleshooting

### Error: "No module named fastapi"

```bash
venv\Scripts\activate
pip install -r requirements.txt
```

### Error: "Address already in use"

Otro proceso está usando los puertos 8000 o 3000.

```bash
# Ver qué procesos usan los puertos
netstat -ano | findstr :8000
netstat -ano | findstr :3000
# Matar el proceso ID mostrado
taskkill /F /PID <ID>
```

### Precios no se actualizan

Los precios requieren actualización manual hasta implementar web scraping completo.
Para actualizar un precio:

```javascript
// En consola del navegador:
await fetch('http://localhost:8000/api/market/update-price/AAPL?price=15000', {method: 'POST'})
```

## 📊 API Endpoints

### Portfolio

- `GET /api/portfolio/summary` - Resumen general
- `GET /api/portfolio/positions` - Posiciones abiertas

### Operations

- `POST /api/operations` - Crear operación
- `GET /api/operations` - Historial
- `DELETE /api/operations/{id}` - Eliminar

### Market Data

- `GET /api/market/mep` - Cotización MEP actual
- `GET /api/market/quote/{ticker}` - Precio de instrumento
- `POST /api/market/update-price/{ticker}` - Actualizar manual

### AI

- `POST /api/ai/analyze` - Análisis pre-operación
- `POST /api/ai/chat` - Chat con asistente

### Alerts

- `GET /api/alerts` - Alertas activas
- `POST /api/alerts/{id}/acknowledge` - Marcar como leída

## 🔐 Seguridad

- **Local First**: Todos los datos se guardan en tu PC
- **No credenciales**: No se almacenan contraseñas de brokers
- **Base de datos local**: SQLite en `backend/wallstreet.db`
- **Backups**: Carpeta `backups/` (implementar rutina manual)

## 📈 Roadmap

### v1.0 (Actual)

- ✅ Dashboard funcional
- ✅ CRUD de operaciones
- ✅ Análisis con IA
- ✅ Sistema de alertas

### v1.1 (Próximo)

- [ ] IOL API integration
- [ ] Auto-scraping BYMA
- [ ] Gráficos históricos
- [ ] Export Excel/CSV

### v2.0 (Futuro)

- [ ] Versión web (deploy online)
- [ ] Mobile app
- [ ] Backtesting
- [ ] Portafolio suggestions

## 📞 Soporte

Para problemas o sugerencias, revisar:

1. Esta documentación
2. Consola del navegador (F12)
3. Logs del servidor backend

## 📜 Licencia

Uso personal. Desarrollado como herramienta de aprendizaje para trading argentino.

---

**Disclaimer**: Este software es una herramienta de seguimiento y análisis. Las decisiones de inversión son responsabilidad exclusiva del usuario.

---

## 🧠 Arquitectura del Sistema (Brain v2)

Este proyecto utiliza una arquitectura experimental basada en **agentes autónomos** orquestados por un “Brain”.

### Agentes
- **Quant**: detecta oportunidades (mock / datos simulados)
- **Compliance**: valida reglas de riesgo y exposición
- **Trader**: ejecuta la orden (simulada, idempotente)
- **Monitor**: sigue el estado de la orden y cierra la oportunidad

Cada agente:
- Corre de forma secuencial
- Usa su propia sesión de base de datos
- No comparte estado mutable directo con otros agentes

---

## 🔒 Guardrails (Kill Switch)

El sistema tiene frenos automáticos de seguridad:

- Límite diario de oportunidades procesadas
- Límite de errores por hora
- Protección contra loops descontrolados

Si un guardrail se viola:
- Se genera una alerta crítica
- El sistema entra en modo **PAUSED**

---

## 📊 Observabilidad

El sistema emite logs estructurados en formato JSON:
- Heartbeat periódico con métricas
- Alertas críticas con contexto
- Eventos de error por agente

Esto permite integrar fácilmente:
- Dashboards
- Alertas externas (Telegram / Slack en el futuro)

---

## ⚙️ Modos de Ejecución

Configurables en `backend/config.py`:

- **DESIGN** → una pasada y salida (debug / pruebas)
- **PAPER** → simulación continua (estado actual)
- **LIVE_LIMITED / LIVE** → reservados para broker real
- **PAUSED** → estado de emergencia

⚠️ Actualmente **NO opera con dinero real**.

