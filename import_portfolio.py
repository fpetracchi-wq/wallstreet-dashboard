"""
Import portfolio from IOL data to Wallstreet Dashboard
Loads all 25 current positions with actual prices
"""

import httpx
import asyncio
from datetime import datetime

API_BASE = "http://localhost:8001/api"

# Portfolio data from IOL screenshots (20 Jan 2026)
PORTFOLIO = [
    # CEDEARs
    {"instrument": "AAPL", "type": "CEDEAR", "quantity": 8, "avg_price": 12160.0, "current_price": 18240.0},
    {"instrument": "AN29", "type": "BONO", "quantity": 1, "avg_price": 136705.0, "current_price": 134990.0},
    {"instrument": "B", "type": "CEDEAR", "quantity": 10, "avg_price": 11807.0, "current_price": 36290.0},
    {"instrument": "CVX", "type": "CEDEAR", "quantity": 6, "avg_price": 11543.0, "current_price": 15950.0},
    {"instrument": "GOOGL", "type": "CEDEAR", "quantity": 27, "avg_price": 3605.0, "current_price": 8690.0},
    {"instrument": "KO", "type": "CEDEAR", "quantity": 5, "avg_price": 16700.0, "current_price": 21200.0},
    {"instrument": "MO", "type": "CEDEAR", "quantity": 2, "avg_price": 17962.0, "current_price": 23830.0},
    {"instrument": "MSFT", "type": "CEDEAR", "quantity": 1, "avg_price": 19326.0, "current_price": 23220.0},
    {"instrument": "NVDA", "type": "CEDEAR", "quantity": 21, "avg_price": 8862.0, "current_price": 11700.0},
    {"instrument": "PAAS", "type": "CEDEAR", "quantity": 10, "avg_price": 10235.0, "current_price": 29400.0},
    {"instrument": "PFE", "type": "CEDEAR", "quantity": 6, "avg_price": 6855.0, "current_price": 6795.0},
    {"instrument": "QQQ", "type": "CEDEAR", "quantity": 3, "avg_price": 37875.0, "current_price": 44800.0},
    {"instrument": "SAN", "type": "CEDEAR", "quantity": 2, "avg_price": 39450.0, "current_price": 74900.0},
    {"instrument": "SPY", "type": "CEDEAR", "quantity": 3, "avg_price": 37000.0, "current_price": 52675.0},
    {"instrument": "T", "type": "CEDEAR", "quantity": 8, "avg_price": 11225.0, "current_price": 11650.0},
    {"instrument": "TSLA", "type": "CEDEAR", "quantity": 5, "avg_price": 25800.0, "current_price": 43500.0},
    {"instrument": "VALE", "type": "CEDEAR", "quantity": 21, "avg_price": 5706.0, "current_price": 11100.0},
    {"instrument": "XOM", "type": "CEDEAR", "quantity": 7, "avg_price": 13271.0, "current_price": 19690.0},
]

async def import_portfolio():
    """Import all portfolio positions via API"""
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        print("🚀 Importing portfolio to Wallstreet Dashboard...")
        print(f"📊 Total positions to import: {len(PORTFOLIO)}\n")
        
        imported = 0
        errors = 0
        
        for position in PORTFOLIO:
            try:
                # Create buy operation for each position
                operation_data = {
                    "date": "2025-05-01T12:00:00",  # Approximate date from history
                    "instrument": position["instrument"],
                    "instrument_type": position["type"],
                    "operation_type": "BUY",
                    "quantity": position["quantity"],
                    "price": position["avg_price"],
                    "commission": position["avg_price"] * position["quantity"] * 0.006,  # 0.6% commission
                    "notes": f"Imported from IOL - Current price: ${position['current_price']:,.2f}"
                }
                
                response = await client.post(
                    f"{API_BASE}/operations",
                    json=operation_data
                )
                
                if response.status_code == 200:
                    imported += 1
                    pnl_pct = ((position['current_price'] - position['avg_price']) / position['avg_price']) * 100
                    status = "🟢" if pnl_pct > 0 else "🔴"
                    print(f"{status} {position['instrument']:8s} - {position['quantity']:3d} @ ${position['avg_price']:>10,.2f} → ${position['current_price']:>10,.2f} ({pnl_pct:+.1f}%)")
                else:
                    errors += 1
                    print(f"❌ Error importing {position['instrument']}: {response.status_code}")
                    
            except Exception as e:
                errors += 1
                print(f"❌ Error importing {position['instrument']}: {str(e)}")
        
        print(f"\n✅ Import completed!")
        print(f"   Imported: {imported}/{len(PORTFOLIO)}")
        print(f"   Errors: {errors}")
        
        # Now update current prices
        print(f"\n🔄 Updating current prices...")
        
        for position in PORTFOLIO:
            try:
                response = await client.post(
                    f"{API_BASE}/market/update-price/{position['instrument']}",
                    params={"price": position['current_price']}
                )
                if response.status_code == 200:
                    print(f"✓ {position['instrument']:8s} → ${position['current_price']:,.2f}")
            except Exception as e:
                print(f"⚠️ Could not update price for {position['instrument']}")
        
        # Trigger price refresh
        print(f"\n🔄 Refreshing portfolio calculations...")
        try:
            response = await client.get(f"{API_BASE}/refresh-prices")
            if response.status_code == 200:
                print("✅ Portfolio refreshed successfully!")
        except Exception as e:
            print(f"⚠️ Could not refresh portfolio: {str(e)}")

if __name__ == "__main__":
    asyncio.run(import_portfolio())
