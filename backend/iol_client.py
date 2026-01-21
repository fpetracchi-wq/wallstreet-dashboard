"""
IOL (InvertirOnline) API Client
Handles authentication and API calls to IOL REST API for portfolio sync and market data.
"""

import httpx
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dotenv import load_dotenv
import json

# Load environment variables
load_dotenv()


class IOLClient:
    """Client for IOL (InvertirOnline) REST API"""
    
    def __init__(self, username: str = None, password: str = None):
        """
        Initialize IOL client with credentials.
        
        Args:
            username: IOL username (email). If None, reads from IOL_USERNAME env var
            password: IOL password. If None, reads from IOL_PASSWORD env var
        """
        self.username = username or os.getenv('IOL_USERNAME')
        self.password = password or os.getenv('IOL_PASSWORD')
        
        if not self.username or not self.password:
            raise ValueError("IOL credentials not found. Set IOL_USERNAME and IOL_PASSWORD in .env")
        
        self.base_url = "https://api.invertironline.com"
        self.bearer_token = None
        self.refresh_token = None
        self.token_expires_at = None
        
        # HTTP client with timeout
        self.client = httpx.Client(timeout=30.0)
    
    def authenticate(self) -> Dict:
        """
        Authenticate with IOL and obtain bearer + refresh tokens.
        Bearer token is valid for 15 minutes.
        
        Returns:
            Dict with token info
        
        Raises:
            Exception if authentication fails
        """
        try:
            response = self.client.post(
                f"{self.base_url}/token",
                data={
                    "username": self.username,
                    "password": self.password,
                    "grant_type": "password"
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            if response.status_code != 200:
                raise Exception(f"IOL authentication failed: {response.status_code} - {response.text}")
            
            data = response.json()
            
            self.bearer_token = data.get('access_token')
            self.refresh_token = data.get('refresh_token')
            
            # Token expires in 15 minutes, but we'll refresh at 14 to be safe
            expires_in = data.get('expires_in', 900)  # default 15min
            self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 60)
            
            print(f"✓ IOL authenticated successfully. Token expires at {self.token_expires_at.strftime('%H:%M:%S')}")
            
            return {
                "authenticated": True,
                "expires_at": self.token_expires_at.isoformat(),
                "username": self.username
            }
            
        except Exception as e:
            print(f"❌ IOL authentication error: {str(e)}")
            raise
    
    def refresh_auth_token(self) -> Dict:
        """
        Refresh bearer token using refresh token.
        Should be called before token expires (every ~14 minutes).
        
        Returns:
            Dict with new token info
        """
        if not self.refresh_token:
            print("⚠️ No refresh token available, re-authenticating...")
            return self.authenticate()
        
        try:
            response = self.client.post(
                f"{self.base_url}/token",
                data={
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token"
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            if response.status_code != 200:
                print("⚠️ Token refresh failed, re-authenticating...")
                return self.authenticate()
            
            data = response.json()
            
            self.bearer_token = data.get('access_token')
            self.refresh_token = data.get('refresh_token')
            
            expires_in = data.get('expires_in', 900)
            self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 60)
            
            print(f"✓ IOL token refreshed. New expiry: {self.token_expires_at.strftime('%H:%M:%S')}")
            
            return {
                "refreshed": True,
                "expires_at": self.token_expires_at.isoformat()
            }
            
        except Exception as e:
            print(f"⚠️ Token refresh error: {str(e)}, re-authenticating...")
            return self.authenticate()
    
    def _ensure_authenticated(self):
        """Ensure we have a valid bearer token, refresh if needed"""
        if not self.bearer_token:
            self.authenticate()
            return
        
        # Refresh if token is about to expire
        if self.token_expires_at and datetime.now() >= self.token_expires_at:
            self.refresh_auth_token()
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict:
        """
        Make authenticated request to IOL API with auto token refresh.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (e.g., '/api/v2/portafolio/argentina')
            **kwargs: Additional arguments for httpx request
        
        Returns:
            Response JSON
        """
        self._ensure_authenticated()
        
        headers = kwargs.pop('headers', {})
        headers['Authorization'] = f'Bearer {self.bearer_token}'
        
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = self.client.request(method, url, headers=headers, **kwargs)
            
            # If 401, token expired, refresh and retry
            if response.status_code == 401:
                print("⚠️ Token expired during request, refreshing...")
                self.refresh_auth_token()
                headers['Authorization'] = f'Bearer {self.bearer_token}'
                response = self.client.request(method, url, headers=headers, **kwargs)
            
            response.raise_for_status()
            return response.json()
            
        except httpx.HTTPStatusError as e:
            print(f"❌ IOL API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            print(f"❌ IOL request error: {str(e)}")
            raise
    
    # --- PORTFOLIO ENDPOINTS ---
    
    def get_portfolio(self, country: str = "argentina") -> List[Dict]:
        """
        Get all positions in portfolio.
        
        Args:
            country: Market country ('argentina' or 'estados_unidos')
        
        Returns:
            List of positions with details
        """
        positions = self._make_request('GET', f'/api/v2/portafolio/{country}')
        
        print(f"✓ Retrieved {len(positions.get('activos', []))} positions from IOL")
        
        return positions.get('activos', [])
    
    def get_account_status(self) -> Dict:
        """
        Get account balance and available funds.
        
        Returns:
            Dict with account status (pesos, dollars, etc.)
        """
        status = self._make_request('GET', '/api/v2/estadocuenta')
        
        print(f"✓ Account balance retrieved")
        
        return status
    
    def get_operations(self, filtro: str = "T", fecha_desde: str = None, fecha_hasta: str = None) -> List[Dict]:
        """
        Get operation history.
        
        Args:
            filtro: Operation type filter ('T' = all, 'C' = buy, 'V' = sell)
            fecha_desde: Start date (YYYY-MM-DD)
            fecha_hasta: End date (YYYY-MM-DD)
        
        Returns:
            List of operations
        """
        if not fecha_desde:
            # Default: last 30 days
            fecha_desde = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not fecha_hasta:
            fecha_hasta = datetime.now().strftime("%Y-%m-%d")
        
        operations = self._make_request(
            'GET',
            f'/api/v2/operaciones?filtro={filtro}&fechaDesde={fecha_desde}&fechaHasta={fecha_hasta}'
        )
        
        print(f"✓ Retrieved {len(operations)} operations from IOL")
        
        return operations
    
    # --- MARKET DATA ENDPOINTS ---
    
    def get_quote(self, market: str, ticker: str, settlement: str = "t2") -> Dict:
        """
        Get real-time quote for an instrument.
        
        Args:
            market: Market code (e.g., 'bCBA' for BCBA)
            ticker: Instrument ticker (e.g., 'AAPL', 'AL30')
            settlement: Settlement type ('t0', 't1', 't2')
        
        Returns:
            Quote data with bid/ask/last price
        """
        quote = self._make_request(
            'GET',
            f'/api/v2/Cotizaciones/{market}/{ticker}/{settlement}'
        )
        
        return quote
    
    def get_market_panel(self, market: str = "bCBA", panel: str = "GENERAL") -> List[Dict]:
        """
        Get full market panel with multiple instruments.
        
        Args:
            market: Market code
            panel: Panel name (GENERAL, CEDEARS, BONOS, etc.)
        
        Returns:
            List of instruments with quotes
        """
        panel_data = self._make_request(
            'GET',
            f'/api/v2/Cotizaciones/Paneles/{market}/{panel}'
        )
        
        return panel_data.get('titulos', [])
    
    def get_all_instruments(self, market: str = "bCBA") -> List[Dict]:
        """
        Get list of all available instruments in a market.
        
        Args:
            market: Market code
        
        Returns:
            List of all instruments
        """
        instruments = self._make_request(
            'GET',
            f'/api/v2/Titulos/Cotizacion/Instrumentos/{market}'
        )
        
        return instruments.get('titulos', [])
    
    def search_instruments(self, query: str, market: str = "bCBA") -> List[Dict]:
        """
        Search for instruments by name or ticker (works 24/7).
        
        Args:
            query: Search term
            market: Market code
        
        Returns:
            List of matching instruments
        """
        try:
            # Use the buscar endpoint which works even when market is closed
            results = self._make_request(
                'GET',
                f'/api/v2/Titulos/buscar?texto={query}&mercado={market}'
            )
            return results if isinstance(results, list) else []
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    # --- UTILITY METHODS ---
    
    def test_connection(self) -> Dict:
        """
        Test connection to IOL API.
        
        Returns:
            Dict with connection status
        """
        try:
            auth_result = self.authenticate()
            account = self.get_account_status()
            
            return {
                "connected": True,
                "authenticated": True,
                "username": self.username,
                "account_number": account.get('numeroCuenta'),
                "expires_at": self.token_expires_at.isoformat() if self.token_expires_at else None
            }
        except Exception as e:
            return {
                "connected": False,
                "error": str(e)
            }
    
    def close(self):
        """Close HTTP client"""
        self.client.close()
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


# Example usage
if __name__ == "__main__":
    # Test connection
    with IOLClient() as client:
        print("Testing IOL API connection...")
        
        # Test auth
        status = client.test_connection()
        print(f"\nConnection status: {json.dumps(status, indent=2)}")
        
        if status['connected']:
            # Get portfolio
            portfolio = client.get_portfolio()
            print(f"\nPortfolio has {len(portfolio)} positions")
            
            if portfolio:
                print("\nFirst position:")
                print(json.dumps(portfolio[0], indent=2, ensure_ascii=False))
