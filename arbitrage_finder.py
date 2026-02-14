import requests
import json
from typing import List, Dict, Optional, Tuple
from difflib import SequenceMatcher
from datetime import datetime

class KalshiClient:
    """Client for Kalshi prediction market API."""
    
    BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_markets(self, status: str = "open", limit: int = 100) -> List[Dict]:
        """Fetch markets from Kalshi."""
        url = f"{self.BASE_URL}/markets"
        params = {"status": status, "limit": limit}
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data.get("markets", [])
        except Exception as e:
            print(f"Error fetching Kalshi markets: {e}")
            return []
    
    def get_market_orderbook(self, ticker: str) -> Optional[Dict]:
        """Fetch orderbook for a specific market."""
        url = f"{self.BASE_URL}/markets/{ticker}/orderbook"
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error fetching orderbook for {ticker}: {e}")
            return None
    
    def normalize_price(self, price_cents: Optional[int]) -> Optional[float]:
        """Convert Kalshi price (cents) to probability (0-1)."""
        if price_cents is None:
            return None
        return price_cents / 100.0


class PolymarketClient:
    """Client for Polymarket Gamma API."""
    
    GAMMA_URL = "https://gamma-api.polymarket.com"
    CLOB_URL = "https://clob.polymarket.com"
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_markets(self, active: bool = True, limit: int = 100) -> List[Dict]:
        """Fetch markets from Polymarket Gamma API."""
        url = f"{self.GAMMA_URL}/markets"
        params = {"active": str(active).lower(), "limit": limit}
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error fetching Polymarket markets: {e}")
            return []
    
    def get_market_price(self, token_id: str) -> Optional[float]:
        """Fetch current price from CLOB API."""
        url = f"{self.CLOB_URL}/price"
        params = {"token_id": token_id, "side": "buy"}
        
        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            # Price comes as string, convert to float
            return float(data.get("price", 0))
        except Exception as e:
            return None
    
    def get_market_midpoint(self, token_id: str) -> Optional[float]:
        """Fetch midpoint price from CLOB API."""
        url = f"{self.CLOB_URL}/midpoint"
        params = {"token_id": token_id}
        
        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            return float(data.get("midpoint", 0))
        except Exception as e:
            return None


class ArbitrageEngine:
    """Engine for finding arbitrage opportunities between prediction markets."""
    
    def __init__(self, kalshi_client: KalshiClient, polymarket_client: PolymarketClient):
        self.kalshi = kalshi_client
        self.polymarket = polymarket_client
        self.min_similarity = 0.7  # Minimum title similarity to consider match
        self.min_price_diff = 0.05  # Minimum 5% price difference for arbitrage
    
    def similarity(self, a: str, b: str) -> float:
        """Calculate string similarity between two titles."""
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()
    
    def find_matching_markets(
        self, 
        kalshi_markets: List[Dict], 
        polymarket_markets: List[Dict]
    ) -> List[Tuple[Dict, Dict, float]]:
        """Find matching markets between platforms."""
        matches = []
        
        for k_market in kalshi_markets:
            k_title = k_market.get("title", "")
            if not k_title:
                continue
            
            for p_market in polymarket_markets:
                p_question = p_market.get("question", "")
                if not p_question:
                    continue
                
                # Calculate similarity
                sim = self.similarity(k_title, p_question)
                
                if sim >= self.min_similarity:
                    matches.append((k_market, p_market, sim))
        
        # Sort by similarity (highest first)
        matches.sort(key=lambda x: x[2], reverse=True)
        return matches
    
    def calculate_arbitrage(
        self, 
        kalshi_market: Dict, 
        polymarket_market: Dict
    ) -> Optional[Dict]:
        """Calculate arbitrage opportunity between two markets."""
        # Get Kalshi price (midpoint of bid/ask)
        k_yes_bid = kalshi_market.get("yes_bid")
        k_yes_ask = kalshi_market.get("yes_ask")
        
        if k_yes_bid is None or k_yes_ask is None:
            return None
        
        k_price = (k_yes_bid + k_yes_ask) / 2 / 100.0  # Convert cents to probability
        
        # Get Polymarket price
        # Try to get from outcomes
        outcomes = polymarket_market.get("outcomes", [])
        p_price = None
        
        if outcomes and len(outcomes) > 0:
            # Usually first outcome is "Yes"
            first_outcome = outcomes[0]
            if "price" in first_outcome:
                p_price = float(first_outcome["price"])
            elif "probability" in first_outcome:
                p_price = float(first_outcome["probability"])
        
        # Fallback to midpoint from token_id
        if p_price is None:
            tokens = polymarket_market.get("tokens", [])
            if tokens:
                token_id = tokens[0].get("token_id")
                if token_id:
                    p_price = self.polymarket.get_market_midpoint(token_id)
        
        if p_price is None:
            return None
        
        # Calculate price difference
        price_diff = abs(k_price - p_price)
        price_diff_pct = price_diff * 100
        
        # Only report if difference exceeds threshold
        if price_diff < self.min_price_diff:
            return None
        
        # Determine which side to buy on each platform
        if k_price < p_price:
            # Buy YES on Kalshi (cheaper), Buy NO on Polymarket (implied cheaper)
            action = "Buy YES on Kalshi, Buy NO on Polymarket"
            profit = (p_price - k_price) * 100  # Profit percentage
        else:
            # Buy YES on Polymarket, Buy NO on Kalshi
            action = "Buy YES on Polymarket, Buy NO on Kalshi"
            profit = (k_price - p_price) * 100
        
        return {
            "kalshi_ticker": kalshi_market.get("ticker"),
            "kalshi_title": kalshi_market.get("title"),
            "kalshi_price": k_price,
            "polymarket_slug": polymarket_market.get("slug"),
            "polymarket_question": polymarket_market.get("question"),
            "polymarket_price": p_price,
            "price_diff": price_diff,
            "price_diff_pct": price_diff_pct,
            "action": action,
            "potential_profit_pct": profit,
            "kalshi_url": f"https://kalshi.com/markets/{kalshi_market.get('ticker', '')}",
            "polymarket_url": f"https://polymarket.com/event/{polymarket_market.get('slug', '')}"
        }
    
    def find_arbitrage_opportunities(self) -> List[Dict]:
        """Main method to find all arbitrage opportunities."""
        print("Fetching markets from Kalshi...")
        kalshi_markets = self.kalshi.get_markets(limit=200)
        print(f"Found {len(kalshi_markets)} Kalshi markets")
        
        print("Fetching markets from Polymarket...")
        polymarket_markets = self.polymarket.get_markets(limit=200)
        print(f"Found {len(polymarket_markets)} Polymarket markets")
        
        print(f"\nFinding matching markets (similarity threshold: {self.min_similarity})...")
        matches = self.find_matching_markets(kalshi_markets, polymarket_markets)
        print(f"Found {len(matches)} potential matches")
        
        print(f"\nAnalyzing arbitrage opportunities (min diff: {self.min_price_diff*100}%)...")
        opportunities = []
        
        for k_market, p_market, similarity in matches:
            arb = self.calculate_arbitrage(k_market, p_market)
            if arb:
                arb["similarity"] = similarity
                opportunities.append(arb)
        
        # Sort by potential profit (highest first)
        opportunities.sort(key=lambda x: x["potential_profit_pct"], reverse=True)
        
        return opportunities


def format_opportunity(opp: Dict, index: int) -> str:
    """Format an arbitrage opportunity for display."""
    return f"""
{'='*80}
ARBITRAGE OPPORTUNITY #{index + 1}
{'='*80}
Similarity: {opp['similarity']:.2%}

Kalshi:
  Ticker: {opp['kalshi_ticker']}
  Title: {opp['kalshi_title'][:80]}...
  YES Price: {opp['kalshi_price']:.2%} ({opp['kalshi_price']*100:.0f}¢)
  URL: {opp['kalshi_url']}

Polymarket:
  Slug: {opp['polymarket_slug']}
  Question: {opp['polymarket_question'][:80]}...
  YES Price: {opp['polymarket_price']:.2%}
  URL: {opp['polymarket_url']}

Price Difference: {opp['price_diff_pct']:.2f}%
Action: {opp['action']}
Potential Profit: {opp['potential_profit_pct']:.2f}%
{'='*80}
"""


def main():
    """Main entry point."""
    print("="*80)
    print("KALSHI-POLYMARKET ARBITRAGE FINDER")
    print("="*80)
    print(f"Scan started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Initialize clients
    kalshi_client = KalshiClient()
    polymarket_client = PolymarketClient()
    engine = ArbitrageEngine(kalshi_client, polymarket_client)
    
    # Find opportunities
    opportunities = engine.find_arbitrage_opportunities()
    
    # Display results
    print()
    print("="*80)
    print(f"RESULTS: Found {len(opportunities)} arbitrage opportunities")
    print("="*80)
    
    if not opportunities:
        print("\nNo arbitrage opportunities found at this time.")
        print("Try adjusting the price difference threshold or check during market hours.")
    else:
        for i, opp in enumerate(opportunities[:10]):  # Show top 10
            print(format_opportunity(opp, i))
        
        if len(opportunities) > 10:
            print(f"\n... and {len(opportunities) - 10} more opportunities")
    
    print()
    print("="*80)
    print("Scan completed")
    print("="*80)
    
    return opportunities


if __name__ == "__main__":
    main()
