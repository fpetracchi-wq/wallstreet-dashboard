"""
FastAPI backend server for Wallstreet Trading Dashboard.
Provides REST API for portfolio management, market data, and AI assistance.
"""

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import json

from database import (
    get_db, init_db, Operation, Position, Alert, Analysis,
    InstrumentType, OperationType, OperationStatus, AlertType, AlertSeverity
)
from calculator import PortfolioCalculator
from market_data import MarketDataFetcher
from alerts import AlertEngine
from ai_assistant import AIAssistant
from iol_client import IOLClient
from iol_sync import IOLSyncService
from opportunity_engine import OpportunityEngine
import os
from pathlib import Path
import asyncio

# Load config with absolute path
config_path = Path(__file__).parent.parent / 'config.json'
with open(config_path, 'r') as f:
    config = json.load(f)

# Initialize app
app = FastAPI(title="Wallstreet Trading Dashboard API")

# CORS for local frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
calculator = PortfolioCalculator(config)
market_data = MarketDataFetcher()
alert_engine =AlertEngine(config)
ai_assistant = AIAssistant(config)

# Initialize IOL services if enabled
iol_client = None
iol_sync_service = None
opportunity_engine = None
if os.getenv('IOL_USERNAME') and os.getenv('IOL_PASSWORD'):
    try:
        iol_client = IOLClient()
        iol_sync_service = IOLSyncService(config, iol_client)
        opportunity_engine = OpportunityEngine(config, iol_client, ai_assistant)
        print("✓ IOL API integration enabled")
        print("✓ Opportunity detection engine enabled")
    except Exception as e:
        print(f"⚠️ IOL API disabled: {str(e)}")


# Pydantic models for API
class OperationCreate(BaseModel):
    date: Optional[datetime] = None
    instrument: str
    instrument_type: InstrumentType
    operation_type: OperationType
    quantity: int
    price: float
    commission: float = 0.0
    notes: Optional[str] = None


class OperationResponse(BaseModel):
    id: str
    date: datetime
    instrument: str
    instrument_type: str
    operation_type: str
    quantity: int
    price: float
    commission: float
    total_cost: float
    status: str
    notes: Optional[str]

    class Config:
        from_attributes = True


class PositionResponse(BaseModel):
    id: str
    instrument: str
    instrument_type: str
    quantity: float  # Changed from int to support FCIs with fractional quantities
    avg_buy_price: float
    current_price: float
    current_value: float
    pnl_pesos: float
    pnl_percent: float
    pnl_vs_mep: Optional[float]
    last_updated: datetime

    class Config:
        from_attributes = True


class AlertResponse(BaseModel):
    id: str
    timestamp: datetime
    alert_type: str
    severity: str
    message: str
    related_position: Optional[str]
    acknowledged: bool

    class Config:
        from_attributes = True


class AIAnalysisRequest(BaseModel):
    instrument: str
    instrument_type: str
    operation_type: str
    quantity: int
    price: float


class AIChatRequest(BaseModel):
    message: str


# Startup
@app.on_event("startup")
async def startup():
    init_db()
    print("✓ Wallstreet Dashboard API running on http://localhost:8001")
    
    # Start IOL auto-sync if enabled
    if iol_sync_service:
        sync_interval = config.get('iol_api', {}).get('sync_interval_seconds', 60)
        print(f"✓ Starting IOL auto-sync (every {sync_interval}s)")
        asyncio.create_task(iol_sync_service.sync_loop(interval_seconds=sync_interval))


# --- PORTFOLIO ENDPOINTS ---

@app.get("/api/portfolio/summary")
async def get_portfolio_summary(db: Session = Depends(get_db)):
    """Get overall portfolio summary with P&L and composition"""
    positions = db.query(Position).all()
    
    positions_data = []
    for pos in positions:
        positions_data.append({
            'instrument': pos.instrument,
            'instrument_type': pos.instrument_type.value,
            'total_invested': pos.avg_buy_price * pos.quantity,
            'current_value': pos.current_value,
            'pnl_pesos': pos.pnl_pesos,
            'pnl_percent': pos.pnl_percent
        })
    
    summary = calculator.calculate_portfolio_summary(positions_data)
    
    # Get active alerts count
    active_alerts = db.query(Alert).filter(Alert.acknowledged == False).count()
    
    # Get MEP
    mep = await market_data.get_mep_price()
    
    summary['active_alerts'] = active_alerts
    summary['mep_price'] = mep['promedio']
    summary['last_updated'] = datetime.now().isoformat()
    
    return summary


@app.get("/api/portfolio/positions", response_model=List[PositionResponse])
async def get_positions(db: Session = Depends(get_db)):
    """Get all open positions"""
    positions = db.query(Position).all()
    return positions


# --- OPERATIONS ENDPOINTS ---

@app.post("/api/operations", response_model=OperationResponse)
async def create_operation(op: OperationCreate, db: Session = Depends(get_db)):
    """Create a new operation (buy or sell)"""
    
    # Calculate total cost
    total_cost = (op.quantity * op.price) + op.commission
    
    # Create operation
    operation = Operation(
        date=op.date or datetime.now(),
        instrument=op.instrument.upper(),
        instrument_type=op.instrument_type,
        operation_type=op.operation_type,
        quantity=op.quantity,
        price=op.price,
        commission=op.commission,
        total_cost=total_cost,
        notes=op.notes
    )
    
    db.add(operation)
    db.commit()
    db.refresh(operation)
    
    # Update or create position
    await update_position_from_operation(operation, db)
    
    # Check for alerts
    position = db.query(Position).filter(Position.instrument == op.instrument.upper()).first()
    if position:
        position_dict = {
            'instrument': position.instrument,
            'pnl_percent': position.pnl_percent,
            'pnl_vs_mep': position.pnl_vs_mep
        }
        alerts = alert_engine.check_position_alerts(position_dict)
        for alert_data in alerts:
            alert = Alert(**alert_data)
            db.add(alert)
        db.commit()
    
    return operation


@app.get("/api/operations", response_model=List[OperationResponse])
async def get_operations(
    limit: int = 50,
    instrument: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get operations history"""
    query = db.query(Operation)
    
    if instrument:
        query = query.filter(Operation.instrument == instrument.upper())
    
    operations = query.order_by(Operation.date.desc()).limit(limit).all()
    return operations


@app.delete("/api/operations/{operation_id}")
async def delete_operation(operation_id: str, db: Session = Depends(get_db)):
    """Delete an operation"""
    operation = db.query(Operation).filter(Operation.id == operation_id).first()
    
    if not operation:
        raise HTTPException(status_code=404, detail="Operation not found")
    
    db.delete(operation)
    db.commit()
    
    return {"message": "Operation deleted", "id": operation_id}


# --- MARKET DATA ENDPOINTS ---

@app.get("/api/market/mep")
async def get_mep():
    """Get current MEP price"""
    return await market_data.get_mep_price()


@app.get("/api/market/quote/{ticker}")
async def get_quote(ticker: str, instrument_type: str = "CEDEAR"):
    """Get current quote for an instrument"""
    return await market_data.get_instrument_price(ticker, instrument_type)


@app.post("/api/market/update-price/{ticker}")
async def update_price_manual(ticker: str, price: float):
    """Manually update price for an instrument"""
    return market_data.update_price_manual(ticker, price)


@app.get("/api/market/lecaps")
async def get_lecaps():
    """Get all LECAPs with current TIRs"""
    return await market_data.get_lecaps_tir()


# --- ALERTS ENDPOINTS ---

@app.get("/api/alerts", response_model=List[AlertResponse])
async def get_alerts(
    acknowledged: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    """Get alerts"""
    query = db.query(Alert)
    
    if acknowledged is not None:
        query = query.filter(Alert.acknowledged == acknowledged)
    
    alerts = query.order_by(Alert.timestamp.desc()).limit(20).all()
    return alerts


@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, db: Session = Depends(get_db)):
    """Mark alert as acknowledged"""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    alert.acknowledged = True
    db.commit()
    
    return {"message": "Alert acknowledged", "id": alert_id}


# --- AI ASSISTANT ENDPOINTS ---

@app.post("/api/ai/analyze")
async def analyze_operation(req: AIAnalysisRequest, db: Session = Depends(get_db)):
    """Get AI analysis before making an operation"""
    
    # Get current MEP
    mep_data = await market_data.get_mep_price()
    current_mep = mep_data['promedio']
    
    # Get current positions
    positions = db.query(Position).all()
    positions_data = [
        {
            'instrument': p.instrument,
            'current_value': p.current_value
        }
        for p in positions
    ]
    
    # Run analysis
    analysis = ai_assistant.analyze_pre_operation(
        instrument=req.instrument,
        instrument_type=req.instrument_type,
        operation_type=req.operation_type,
        quantity=req.quantity,
        price=req.price,
        current_mep=current_mep,
        current_positions=positions_data
    )
    
    # Store analysis
    analysis_record = Analysis(
        analysis_type="PRE_OPERATION",
        instrument=req.instrument,
        data=json.dumps(analysis),
        recommendation=analysis['recommendation'].get('action', 'N/A')
    )
    db.add(analysis_record)
    db.commit()
    
    return analysis


@app.post("/api/ai/chat")
async def ai_chat(req: AIChatRequest, db: Session = Depends(get_db)):
    """Chat with AI assistant with full context"""
    
    # Get context data
    positions = db.query(Position).all()
    mep_data = await market_data.get_mep_price()
    
    # Get recent operations (last 5) to know what user just did
    recent_ops = db.query(Operation).order_by(Operation.date.desc()).limit(5).all()
    ops_list = [
        f"{op.operation_type.value} {op.quantity} {op.instrument} @ ${op.price:,.2f} ({op.date.strftime('%Y-%m-%d')})"
        for op in recent_ops
    ]
    
    # Get active opportunities if engine is available
    active_opportunities = []
    if opportunity_engine:
        # We try to get from cache or quick scan if possible, but for chat context
        # we can just re-scan or get last known. For now, let's scan quickly.
        try:
            active_opportunities = await opportunity_engine.scan_all_opportunities(db, mep_data['promedio'])
            # Simplified list for prompt context to save tokens
            active_opportunities = [
                f"{opp['title']} ({opp['ticker']}): {opp['description']} - Score: {opp['score']}"
                for opp in active_opportunities[:5]
            ]
        except Exception:
            active_opportunities = []
    
    # Build detailed context with position data
    positions_list = []
    total_pnl = 0
    for pos in positions:
        pos_data = {
            'instrument': pos.instrument,
            'type': pos.instrument_type.value,
            'quantity': pos.quantity,
            'avg_price': pos.avg_buy_price,
            'current_price': pos.current_price,
            'pnl_percent': pos.pnl_percent,
            'pnl_pesos': pos.pnl_pesos
        }
        positions_list.append(pos_data)
        total_pnl += pos.pnl_pesos
    
    context = {
        'mep_price': mep_data['promedio'],
        'open_positions': len(positions),
        'positions': positions_list,
        'total_pnl': total_pnl,
        'available_capital': config['capital']['learning'],
        'recent_operations': ops_list,
        'active_opportunities': active_opportunities
    }
    
    response = ai_assistant.chat_response(req.message, context)
    
    return {"response": response, "timestamp": datetime.now().isoformat()}


# --- HELPER FUNCTIONS ---

async def update_position_from_operation(operation: Operation, db: Session):
    """Update or create position based on operation"""
    
    position = db.query(Position).filter(
        Position.instrument == operation.instrument
    ).first()
    
    if operation.operation_type == OperationType.BUY:
        if position:
            # Update existing position
            total_quantity = position.quantity + operation.quantity
            total_cost = (position.avg_buy_price * position.quantity) + operation.total_cost
            new_avg_price = total_cost / total_quantity
            
            position.quantity = total_quantity
            position.avg_buy_price = new_avg_price
        else:
            # Create new position
            position = Position(
                instrument=operation.instrument,
                instrument_type=operation.instrument_type,
                quantity=operation.quantity,
                avg_buy_price=operation.price,
                current_price=operation.price,
                current_value=operation.quantity * operation.price,
                pnl_pesos=0.0,
                pnl_percent=0.0
            )
            db.add(position)
    
    elif operation.operation_type == OperationType.SELL:
        if position:
            position.quantity -= operation.quantity
            
            if position.quantity <= 0:
                # Close position
                db.delete(position)
                return
    
    # Recalculate P&L
    if position:
        pnl_data = calculator.calculate_position_pnl(
            position.avg_buy_price,
            position.current_price,
            position.quantity
        )
        position.pnl_pesos = pnl_data['pnl_pesos']
        position.pnl_percent = pnl_data['pnl_percent']
        position.current_value = pnl_data['current_value']
        position.last_updated = datetime.now()
    
    db.commit()


# --- IOL API ENDPOINTS ---

@app.get("/api/iol/status")
async def get_iol_status():
    """Get IOL API connection status"""
    if not iol_client:
        return {
            "enabled": False,
            "reason": "IOL credentials not configured"
        }
    
    return {
        "enabled": True,
        "connected": iol_client.bearer_token is not None,
        "username": iol_client.username,
        "last_sync": iol_sync_service.last_sync.isoformat() if iol_sync_service and iol_sync_service.last_sync else None,
        "token_expires_at": iol_client.token_expires_at.isoformat() if iol_client.token_expires_at else None
    }

@app.post("/api/iol/sync")
async def trigger_iol_sync(db: Session = Depends(get_db)):
    """Manually trigger IOL portfolio sync"""
    if not iol_sync_service:
        raise HTTPException(status_code=503, detail="IOL API not configured")
    
    stats = await iol_sync_service.sync_portfolio(db)
    
    return {
        "message": "IOL sync completed",
        "stats": stats
    }

@app.post("/api/iol/sync-prices")
async def trigger_iol_price_sync(db: Session = Depends(get_db)):
    """Manually trigger IOL price-only sync (faster)"""
    if not iol_sync_service:
        raise HTTPException(status_code=503, detail="IOL API not configured")
    
    stats = await iol_sync_service.sync_prices_only(db)
    
    return {
        "message": "IOL prices synced",
        "stats": stats
    }

@app.get("/api/opportunities")
async def get_opportunities(db: Session = Depends(get_db)):
    """Scan and return trading/investment opportunities"""
    if not opportunity_engine:
        raise HTTPException(status_code=503, detail="Opportunity engine not available")
    
    # Get current MEP
    mep_data = await market_data.get_mep_price()
    mep_price = mep_data['promedio']
    
    # Scan for opportunities
    opportunities = await opportunity_engine.scan_all_opportunities(db, mep_price)
    
    return {
        "opportunities": opportunities,
        "total_found": len(opportunities),
        "timestamp": datetime.now().isoformat(),
        "mep_price": mep_price
    }


# --- BACKGROUND TASKS (would run periodically) ---

@app.get("/api/refresh-prices")
async def refresh_all_prices(db: Session = Depends(get_db)):
    """Manually trigger price refresh for all positions"""
    positions = db.query(Position).all()
    
    for position in positions:
        # Fetch current price
        price_data = await market_data.get_instrument_price(
            position.instrument,
            position.instrument_type.value
        )
        
        if price_data.get('precio', 0) > 0:
            position.current_price = price_data['precio']
            
            # Recalculate P&L
            pnl_data = calculator.calculate_position_pnl(
                position.avg_buy_price,
                position.current_price,
                position.quantity
            )
            position.pnl_pesos = pnl_data['pnl_pesos']
            position.pnl_percent = pnl_data['pnl_percent']
            position.current_value = pnl_data['current_value']
            position.last_updated = datetime.now()
    
    db.commit()
    
    return {"message": "Prices refreshed", "updated": len(positions)}


# =============================================================================
# WATCHLIST ENDPOINTS
# =============================================================================
from watchlist import get_watchlist, add_to_watchlist, remove_from_watchlist

class WatchlistAddRequest(BaseModel):
    ticker: str
    notes: Optional[str] = ""
    target_price: Optional[float] = None

@app.get("/api/watchlist")
async def api_get_watchlist(db: Session = Depends(get_db)):
    """Get all watchlist items with real-time prices (optimized)"""
    watchlist = get_watchlist()
    
    # 1. Get prices from local DB (active positions) to avoid API calls and ensure consistency
    positions = db.query(Position).all()
    local_prices = {
        p.instrument: {
            'price': p.current_price,
            'change': p.pnl_percent # Note: this is PnL, not daily change, but keeps consistency
        } 
        for p in positions
    }
    
    # Enrich with real-time prices
    if len(watchlist) > 0:
        for item in watchlist:
            ticker = item['ticker']
            
            # Strategy A: Use local DB price if available (Fast, Consistent, No Rate Limit)
            if ticker in local_prices:
                item['current_price'] = local_prices[ticker]['price']
                # We don't have daily change in DB efficiently yet, but price is key
                # If we want daily change, we might still need IOL, but let's prioritize consistency
                # item['change_percent'] = ... 
                # Let's try to get live data only if really needed or if we want better data
            
            # Strategy B: If not in local DB, fetch from IOL (if enabled)
            if iol_client and (item.get('current_price') is None or item.get('current_price') == 0):
                try:
                    # Try to get quote from IOL
                    quote = await iol_client.get_cedear_quote(ticker)
                    if quote:
                        item['current_price'] = quote.get('ultimo', 0)
                        item['change_percent'] = quote.get('variacionPorcentual', 0)
                        item['volume'] = quote.get('volumen', 0)
                        item['name'] = quote.get('descripcion', item['ticker'])
                    else:
                        item['current_price'] = None
                except Exception as e:
                    print(f"Watchlist fetch error for {ticker}: {e}")
                    item['current_price'] = None
    
    return watchlist

@app.post("/api/watchlist")
async def api_add_to_watchlist(request: WatchlistAddRequest):
    """Add a ticker to watchlist"""
    result = add_to_watchlist(request.ticker, request.notes, request.target_price)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result

@app.delete("/api/watchlist/{ticker}")
async def api_remove_from_watchlist(ticker: str):
    """Remove a ticker from watchlist"""
    result = remove_from_watchlist(ticker)
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


# =============================================================================
# INSTRUMENT SEARCH (Autocomplete)
# =============================================================================

@app.get("/api/search/instruments")
async def search_instruments(q: str = ""):
    """Search for instruments by ticker or name (for autocomplete) - uses local cache"""
    from instruments_cache import search_local_instruments, get_all_instruments
    
    # If empty query, return all instruments (for frontend cache)
    if len(q) < 1:
        return get_all_instruments()
    
    # Use local cache (works 24/7, no API dependency)
    return search_local_instruments(q)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
