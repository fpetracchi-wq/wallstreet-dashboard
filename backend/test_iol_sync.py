"""
Test script to run IOL portfolio sync and verify results
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

from database import get_db, init_db
from iol_sync import IOLSyncService
import json


async def test_iol_sync():
    """Test IOL sync service"""
    
    print("=" * 60)
    print("IOL PORTFOLIO SYNC TEST")
    print("=" * 60)
    
    # Initialize database
    init_db()
    
    # Get database session
    db = next(get_db())
    
    # Create config (complete version)
    config = {
        "capital": {
            "learning": 900000,
            "preservation": 1500000,
            "liquidity": 600000
        },
        "risk_limits": {
            "max_individual_loss_percent": 10,
            "max_learning_capital_loss_percent": 20
        }
    }
    
    # Create sync service
    sync_service = IOLSyncService(config)
    
    print("\n1. Testing portfolio sync...")
    print("-" * 60)
    stats = await sync_service.sync_portfolio(db)
    
    print("\n" + "=" * 60)
    print("SYNC RESULTS:")
    print("=" * 60)
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    
    # Show positions after sync
    from database import Position
    positions = db.query(Position).all()
    
    print(f"\n\nTOTAL POSITIONS IN DATABASE: {len(positions)}")
    print("-" * 60)
    
    for pos in positions:
        print(f"{pos.instrument:8s} - {pos.quantity:3.0f} @ ${pos.current_price:>10,.2f} ({pos.pnl_percent:+6.2f}%)")
    
    print("\n" + "=" * 60)
    print("✅ SYNC TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_iol_sync())
