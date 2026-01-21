"""
Watchlist Manager - Personal tracking of instruments
"""
import json
import os
from typing import List
from datetime import datetime

WATCHLIST_FILE = os.path.join(os.path.dirname(__file__), "watchlist.json")


def load_watchlist() -> List[dict]:
    """Load watchlist from JSON file"""
    if not os.path.exists(WATCHLIST_FILE):
        return []
    
    try:
        with open(WATCHLIST_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []


def save_watchlist(watchlist: List[dict]) -> bool:
    """Save watchlist to JSON file"""
    try:
        with open(WATCHLIST_FILE, 'w', encoding='utf-8') as f:
            json.dump(watchlist, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Error saving watchlist: {e}")
        return False


def add_to_watchlist(ticker: str, notes: str = "", target_price: float = None) -> dict:
    """Add a ticker to the watchlist"""
    watchlist = load_watchlist()
    
    # Check if already exists
    existing = next((item for item in watchlist if item['ticker'].upper() == ticker.upper()), None)
    if existing:
        return {"success": False, "message": f"{ticker} ya está en tu watchlist"}
    
    new_item = {
        "ticker": ticker.upper(),
        "notes": notes,
        "target_price": target_price,
        "added_date": datetime.now().isoformat(),
        "alerts_enabled": True
    }
    
    watchlist.append(new_item)
    save_watchlist(watchlist)
    
    return {"success": True, "message": f"{ticker} agregado a watchlist", "item": new_item}


def remove_from_watchlist(ticker: str) -> dict:
    """Remove a ticker from the watchlist"""
    watchlist = load_watchlist()
    
    original_len = len(watchlist)
    watchlist = [item for item in watchlist if item['ticker'].upper() != ticker.upper()]
    
    if len(watchlist) == original_len:
        return {"success": False, "message": f"{ticker} no estaba en la watchlist"}
    
    save_watchlist(watchlist)
    return {"success": True, "message": f"{ticker} eliminado de watchlist"}


def get_watchlist() -> List[dict]:
    """Get all watchlist items"""
    return load_watchlist()
