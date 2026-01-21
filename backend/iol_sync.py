"""
IOL Synchronization Service
Syncs portfolio positions, operations, and prices from IOL API to local database.
"""

import asyncio
from datetime import datetime, timedelta
from typing import List, Dict
from sqlalchemy.orm import Session

from database import Position, Operation, InstrumentType, OperationType, get_db
from iol_client import IOLClient
from calculator import PortfolioCalculator


class IOLSyncService:
    """Handles synchronization between IOL API and local database"""
    
    def __init__(self, config: dict, iol_client: IOLClient = None):
        self.config = config
        self.iol_client = iol_client or IOLClient()
        self.calculator = PortfolioCalculator(config)
        self.last_sync = None
    
    async def sync_portfolio(self, db: Session) -> Dict:
        """
        Sync all positions from IOL to local database.
        
        Strategy:
        - Positions in IOL become source of truth
        - Update existing positions in DB
        - Create new positions if not in DB
        - Mark positions as closed if no longer in IOL
        
        Returns:
            Dict with sync statistics
        """
        print("🔄 Starting portfolio sync from IOL...")
        
        try:
            # Get portfolio from IOL
            iol_positions = self.iol_client.get_portfolio("argentina")
            
            stats = {
                "iol_positions": len(iol_positions),
                "updated": 0,
                "created": 0,
                "closed": 0,
                "errors": 0
            }
            
            # Track which positions we've seen from IOL
            iol_tickers = set()
            
            # Process each IOL position
            for iol_pos in iol_positions:
                try:
                    ticker = iol_pos['titulo']['simbolo']
                    iol_tickers.add(ticker)
                    
                    quantity = iol_pos.get('cantidad', 0)
                    
                    # Skip if quantity is 0 (closed position)
                    if quantity <= 0:
                        continue
                    
                    # Map IOL instrument type to our enum
                    iol_type = iol_pos['titulo']['tipo']
                    instrument_type = self._map_instrument_type(iol_type)
                    
                    # Find existing position in DB
                    db_position = db.query(Position).filter(
                        Position.instrument == ticker
                    ).first()
                    
                    if db_position:
                        # Update existing position
                        db_position.quantity = quantity
                        db_position.current_price = iol_pos.get('ultimoPrecio', 0)
                        db_position.avg_buy_price = iol_pos.get('ppc', 0)  # precio promedio de compra
                        
                        # Recalculate P&L
                        pnl_data = self.calculator.calculate_position_pnl(
                            db_position.avg_buy_price,
                            db_position.current_price,
                            db_position.quantity
                        )
                        db_position.pnl_pesos = pnl_data['pnl_pesos']
                        db_position.pnl_percent = pnl_data['pnl_percent']
                        db_position.current_value = pnl_data['current_value']
                        db_position.last_updated = datetime.now()
                        
                        stats["updated"] += 1
                        print(f"  ✓ Updated {ticker}: {quantity} @ ${db_position.current_price:,.2f}")
                        
                    else:
                        # Create new position
                        new_position = Position(
                            instrument=ticker,
                            instrument_type=instrument_type,
                            quantity=quantity,
                            avg_buy_price=iol_pos.get('ppc', 0),
                            current_price=iol_pos.get('ultimoPrecio', 0),
                            current_value=iol_pos.get('valorizado', 0),
                            pnl_pesos=iol_pos.get('gananciaDinero', 0),
                            pnl_percent=iol_pos.get('gananciaPorcentaje', 0)
                        )
                        db.add(new_position)
                        stats["created"] += 1
                        print(f"  ✓ Created {ticker}: {quantity} @ ${new_position.current_price:,.2f}")
                
                except Exception as e:
                    print(f"  ❌ Error processing {ticker}: {str(e)}")
                    stats["errors"] += 1
            
            # Find positions in DB that are no longer in IOL (were sold)
            db_positions = db.query(Position).all()
            for db_pos in db_positions:
                if db_pos.instrument not in iol_tickers:
                    # Position sold on IOL, remove from DB
                    db.delete(db_pos)
                    stats["closed"] += 1
                    print(f"  ✓ Closed {db_pos.instrument} (sold on IOL)")
            
            db.commit()
            
            self.last_sync = datetime.now()
            
            print(f"\n✅ Portfolio sync complete:")
            print(f"   IOL positions: {stats['iol_positions']}")
            print(f"   Updated: {stats['updated']}")
            print(f"   Created: {stats['created']}")
            print(f"   Closed: {stats['closed']}")
            print(f"   Errors: {stats['errors']}")
            
            stats["success"] = True
            stats["last_sync"] = self.last_sync.isoformat()
            
            return stats
            
        except Exception as e:
            print(f"❌ Portfolio sync failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def sync_operations(self, db: Session, days: int = 30) -> Dict:
        """
        Sync recent operations from IOL to local database.
        Prevents duplicates by checking existing operations.
        
        Args:
            db: Database session
            days: Number of days to look back (default 30)
        
        Returns:
            Dict with sync statistics
        """
        print(f"🔄 Syncing operations from last {days} days...")
        
        try:
            # Get operations from IOL
            fecha_desde = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            iol_operations = self.iol_client.get_operations(
                filtro="T",  # All operations
                fecha_desde=fecha_desde
            )
            
            stats = {
                "iol_operations": len(iol_operations),
                "imported": 0,
                "duplicates": 0,
                "errors": 0
            }
            
            for iol_op in iol_operations:
                try:
                    # Extract operation data
                    fecha = datetime.strptime(iol_op['fechaOperacion'], "%Y-%m-%dT%H:%M:%S")
                    ticker = iol_op['simbolo']
                    cantidad = iol_op['cantidadOperada']
                    precio = iol_op['precio']
                    tipo_op = "BUY" if iol_op['tipoOperacion'] == "COMPRA" else "SELL"
                    
                    # Check if operation already exists
                    # (match by date, ticker, quantity, and price)
                    existing = db.query(Operation).filter(
                        Operation.instrument == ticker,
                        Operation.quantity == cantidad,
                        Operation.price == precio,
                        Operation.date >= fecha - timedelta(minutes=5),
                        Operation.date <= fecha + timedelta(minutes=5)
                    ).first()
                    
                    if existing:
                        stats["duplicates"] += 1
                        continue
                    
                    # Create new operation
                    new_op = Operation(
                        date=fecha,
                        instrument=ticker,
                        instrument_type=self._map_instrument_type(iol_op.get('mercado', 'CEDEAR')),
                        operation_type=OperationType.BUY if tipo_op == "BUY" else OperationType.SELL,
                        quantity=cantidad,
                        price=precio,
                        commission=0,  # IOL doesn't provide commission in API
                        total_cost=cantidad * precio,
                        notes=f"Imported from IOL - {iol_op.get('estado', '')}"
                    )
                    
                    db.add(new_op)
                    stats["imported"] += 1
                    print(f"  ✓ Imported {tipo_op} {cantidad} {ticker} @ ${precio:,.2f}")
                
                except Exception as e:
                    print(f"  ❌ Error importing operation: {str(e)}")
                    stats["errors"] += 1
            
            db.commit()
            
            print(f"\n✅ Operations sync complete:")
            print(f"   IOL operations: {stats['iol_operations']}")
            print(f"   Imported: {stats['imported']}")
            print(f"   Duplicates skipped: {stats['duplicates']}")
            print(f"   Errors: {stats['errors']}")
            
            stats["success"] = True
            return stats
            
        except Exception as e:
            print(f"❌ Operations sync failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def sync_prices_only(self, db: Session) -> Dict:
        """
        Quick sync to update only prices of existing positions.
        Faster than full portfolio sync.
        
        Returns:
            Dict with sync statistics
        """
        print("🔄 Syncing prices only...")
        
        try:
            positions = db.query(Position).all()
            
            stats = {
                "positions": len(positions),
                "updated": 0,
                "errors": 0
            }
            
            for position in positions:
                try:
                    # Get current quote from IOL
                    quote = self.iol_client.get_quote(
                        market="bCBA",
                        ticker=position.instrument,
                        settlement="t1"
                    )
                    
                    new_price = quote.get('ultimoPrecio', 0)
                    
                    if new_price > 0:
                        position.current_price = new_price
                        
                        # Recalculate P&L
                        pnl_data = self.calculator.calculate_position_pnl(
                            position.avg_buy_price,
                            position.current_price,
                            position.quantity
                        )
                        position.pnl_pesos = pnl_data['pnl_pesos']
                        position.pnl_percent = pnl_data['pnl_percent']
                        position.current_value = pnl_data['current_value']
                        position.last_updated = datetime.now()
                        
                        stats["updated"] += 1
                
                except Exception as e:
                    print(f"  ⚠️ Could not update {position.instrument}: {str(e)}")
                    stats["errors"] += 1
            
            db.commit()
            
            print(f"✅ Prices updated: {stats['updated']}/{stats['positions']}")
            
            stats["success"] = True
            return stats
            
        except Exception as e:
            print(f"❌ Price sync failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _map_instrument_type(self, iol_type: str) -> InstrumentType:
        """Map IOL instrument type to our enum"""
        iol_type_upper = iol_type.upper()
        
        if "CEDEAR" in iol_type_upper:
            return InstrumentType.CEDEAR
        elif "BONO" in iol_type_upper or "LETRAS" in iol_type_upper:
            return InstrumentType.BONO
        elif "ACCION" in iol_type_upper:
            return InstrumentType.ACCION
        elif "LECAP" in iol_type_upper:
            return InstrumentType.LECAP
        elif "ON" in iol_type_upper or "OBLIG" in iol_type_upper:
            return InstrumentType.ON
        else:
            return InstrumentType.CEDEAR  # Default
    
    async def sync_loop(self, interval_seconds: int = 60):
        """
        Background loop that syncs portfolio periodically.
        
        Args:
            interval_seconds: Seconds between syncs (default 60)
        """
        print(f"🔄 Starting IOL sync loop (every {interval_seconds}s)")
        
        while True:
            try:
                # Get database session
                db = next(get_db())
                
                # Full portfolio sync
                await self.sync_portfolio(db)
                
                # Wait for next sync
                await asyncio.sleep(interval_seconds)
                
            except Exception as e:
                print(f"❌ Sync loop error: {str(e)}")
                await asyncio.sleep(interval_seconds)


# Test sync
if __name__ == "__main__":
    from database import get_db
    
    async def test_sync():
        db = next(get_db())
        sync_service = IOLSyncService(config={})
        
        # Test portfolio sync
        stats = await sync_service.sync_portfolio(db)
        print(f"\nSync stats: {stats}")
    
    asyncio.run(test_sync())
