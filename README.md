# Kalshi-Polymarket Arbitrage Finder

Finds arbitrage opportunities between Kalshi (CFTC-regulated) and Polymarket (crypto) prediction markets.

## How It Works

1. **Fetches markets** from both platforms via their public APIs
2. **Matches markets** by title similarity using fuzzy string matching
3. **Compares prices** - Kalshi uses cents (1-99), Polymarket uses 0.0-1.0
4. **Identifies arbitrage** when price difference exceeds threshold (default 5%)

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python arbitrage_finder.py
```

## Example Output

```
================================================================================
KALSHI-POLYMARKET ARBITRAGE FINDER
================================================================================
Scan started at: 2026-02-13 22:30:00

Fetching markets from Kalshi...
Found 150 Kalshi markets
Fetching markets from Polymarket...
Found 200 Polymarket markets

Finding matching markets (similarity threshold: 0.7)...
Found 25 potential matches

Analyzing arbitrage opportunities (min diff: 5.0%)...

================================================================================
RESULTS: Found 3 arbitrage opportunities
================================================================================

================================================================================
ARBITRAGE OPPORTUNITY #1
================================================================================
Similarity: 92.00%

Kalshi:
  Ticker: BTC-30K-DEC
  Title: Will Bitcoin be above $30,000 on Dec 31, 2026?
  YES Price: 65.00% (65¢)
  URL: https://kalshi.com/markets/BTC-30K-DEC

Polymarket:
  Slug: bitcoin-above-30k-dec-2026
  Question: Will Bitcoin be above $30,000 on Dec 31, 2026?
  YES Price: 58.00%
  URL: https://polymarket.com/event/bitcoin-above-30k-dec-2026

Price Difference: 7.00%
Action: Buy YES on Polymarket, Buy NO on Kalshi
Potential Profit: 7.00%
================================================================================
```

## Key Differences

| Feature | Kalshi | Polymarket |
|---------|--------|------------|
| Price Format | Cents (1-99) | Decimal (0.0-1.0) |
| API | REST | Gamma + CLOB |
| Settlement | Cash (USD) | USDC (crypto) |
| Matching | Ticker | Slug |

## Arbitrage Strategy

When you find an opportunity:
1. **Buy YES** on the platform with the *lower* YES price
2. **Buy NO** on the platform with the *higher* YES price (or buy YES on opposite outcome)
3. **Profit** when the market resolves - one side pays $1, the other $0

## Risk Factors

- Settlement risk (different platforms, different settlement times)
- Liquidity risk (may not be able to fill large orders)
- Fees (trading fees reduce profit)
- Market resolution differences (platforms may resolve differently)
- Capital requirements (need accounts on both platforms with funds)

## Configuration

Edit these values in `arbitrage_finder.py`:

```python
self.min_similarity = 0.7  # Title match threshold (0-1)
self.min_price_diff = 0.05  # Min price difference (5%)
```

## License

MIT
