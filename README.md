# Binance Futures Testnet — Order CLI

A minimal CLI for placing MARKET and LIMIT orders on Binance USDT-M Futures Testnet.
Built for internal use; not a trading framework.

---

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

pip install -r requirements.txt

copy .env.example .env          # then fill in your credentials
```

**Getting testnet credentials:**
1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com) and log in with GitHub
2. Go to **API Key** tab → generate a key pair
3. Paste both values into `.env`

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `BINANCE_API_KEY` | ✅ | Testnet API key |
| `BINANCE_API_SECRET` | ✅ | Testnet API secret |

---

## Usage

```bash
# Market buy (direct)
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit sell (direct, GTC)
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 105000

# Interactive — guided step-by-step prompts
python cli.py --interactive

# Dry run — validate and preview payload, no order submitted
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run

# Input is case-insensitive
python cli.py --symbol btcusdt --side buy --type market --quantity 0.001 --dry-run
```

### Arguments

| Flag | Required | Notes |
|---|---|---|
| `--symbol` | direct mode | e.g. `BTCUSDT`, `1000PEPEUSDT` — case-insensitive |
| `--side` | direct mode | `BUY` or `SELL` — case-insensitive |
| `--type` | direct mode | `MARKET` or `LIMIT` — case-insensitive |
| `--quantity` | direct mode | float > 0 |
| `--price` | LIMIT only | float > 0 |
| `--interactive` | — | Guided prompt mode; all flags optional |
| `--dry-run` | — | Validate and print payload; no API call |

---

## Sample Output

**MARKET order:**

```
  ┌─────────────────────────────────────────┐
  │  ORDER EXECUTED                         │
  ├─────────────────────────────────────────┤
  │  Order ID   : 3928471023                │
  │  Symbol     : BTCUSDT                   │
  │  Side       : BUY                       │
  │  Exec Qty   : 0.001                     │
  │  Avg Price  : 104823.50                 │
  │  Status     : FILLED                    │
  │  Exec Time  : 312.4 ms                  │
  └─────────────────────────────────────────┘
```

**LIMIT order:**

```
  ┌─────────────────────────────────────────┐
  │  LIMIT ORDER CREATED                    │
  ├─────────────────────────────────────────┤
  │  Order ID   : 3928471089                │
  │  Symbol     : BTCUSDT                   │
  │  Side       : SELL                      │
  │  Qty        : 0.001                     │
  │  Limit Price: 105000.0                  │
  │  Status     : NEW                       │
  │  TIF        : GTC                       │
  │  Exec Time  : 287.1 ms                  │
  └─────────────────────────────────────────┘
```

**Dry run:**

```
  DRY RUN — order payload (not submitted)

  ───────────────────────────────────
  symbol         : BTCUSDT
  side           : BUY
  type           : MARKET
  quantity       : 0.001
  ───────────────────────────────────

  DRY RUN - No order was submitted.
```

**Confirmation prompt (all live orders):**

```
  Order Summary
  ───────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
  Price      : MARKET

  Confirm order submission? [y/N]: N
  Order cancelled.
```

**Validation errors:**

```
  LIMIT orders require a valid price (--price).

  Quantity must be greater than zero.

  Unsupported order type 'FOK'. Allowed values: MARKET, LIMIT.

  Order failed: [-1121] Invalid symbol.
```

**Ctrl+C:**

```
  Operation cancelled by user.
```

---

## Logging

All activity is written to `logs/trading_bot.log` (rotating, max 5 MB × 3 backups).
Console output is **warnings and above only** — terminal stays uncluttered.

### Sample log entries

```
2026-06-09 17:14:01 | INFO     | bot.client | Binance client initialised (testnet=https://testnet.binancefuture.com)
2026-06-09 17:14:01 | INFO     | bot.orders | Submitting MARKET order: BTCUSDT BUY qty=0.001
2026-06-09 17:14:02 | INFO     | bot.orders | MARKET order filled: orderId=3928471023 status=FILLED executedQty=0.001 avgPrice=104823.5 elapsed=312.4ms

2026-06-09 17:15:10 | INFO     | bot.orders | Submitting LIMIT order: BTCUSDT SELL qty=0.001 price=105000 GTC
2026-06-09 17:15:10 | WARNING  | bot.orders | LIMIT price 105000.00 deviates 8.3% from mark price 96923.40
2026-06-09 17:15:11 | INFO     | bot.orders | LIMIT order created: orderId=3928471089 status=NEW elapsed=287.1ms

2026-06-09 17:16:00 | WARNING  | cli       | Validation failed: LIMIT orders require --price
2026-06-09 17:16:45 | ERROR    | bot.orders | API rejected MARKET order: [-2019] Margin is insufficient.
2026-06-09 17:17:03 | ERROR    | bot.orders | Network error on MARKET order submission: HTTPSConnectionPool read timed out.
```

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Client factory, testnet URL wiring
│   ├── orders.py          # Order placement, fill fetch, terminal output
│   ├── validators.py      # Pre-flight input validation
│   ├── logging_config.py  # Rotating file logger, quiet console
│   └── exceptions.py      # Typed exception hierarchy
├── logs/
│   └── trading_bot.log
├── cli.py                 # Argparse entrypoint
├── .env.example
├── requirements.txt
└── README.md
```

---

## Assumptions

- Targets **USDT-M Futures Testnet** only (`https://testnet.binancefuture.com`).
  The `testnet=True` flag on `python-binance` applies to Spot only; Futures URL is overridden manually.
- `timeInForce` for LIMIT orders is hardcoded to **GTC**. IOC/FOK can be added trivially if needed.
- Symbol, side, and order type inputs are normalised to uppercase; users can type in any case.
- A confirmation prompt is shown before every live order submission. `--dry-run` skips it entirely.
- MARKET orders fetch a follow-up `futures_get_order` call to retrieve `executedQty` and `avgPrice`. If that call fails, the initial submission response is displayed without fill details.
- A warning is logged (not blocking) when a LIMIT price deviates more than 5% from the current mark price.
- No position management, account queries, or order cancellation — this is an order placer, not a trading client.
