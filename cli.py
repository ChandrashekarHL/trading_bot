#!/usr/bin/env python3
"""
Binance Futures Testnet — order CLI.

Direct mode:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 105000

Interactive mode:
    python cli.py --interactive

Dry run (no order submitted):
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
"""

import argparse
import logging
import sys

# Box-drawing characters require UTF-8; Windows terminals default to CP1252.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

from bot.client import build_client
from bot.exceptions import ClientInitError, OrderPlacementError, OrderValidationError
from bot.logging_config import setup_logging
from bot.orders import (
    build_dry_run_payload,
    format_order_summary,
    place_limit_order,
    place_market_order,
)
from bot.validators import SUPPORTED_SIDES, SUPPORTED_TYPES, normalize_inputs, validate_order

load_dotenv()
setup_logging()

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Place MARKET or LIMIT orders on Binance USDT-M Futures Testnet.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001\n"
            "  python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 105000\n"
            "  python cli.py --interactive\n"
            "  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run"
        ),
    )
    parser.add_argument(
        "--symbol", help="Trading pair symbol, e.g. BTCUSDT, ETHUSDT"
    )
    parser.add_argument(
        "--side", choices=["BUY", "SELL", "buy", "sell"],
        help="Order side: BUY or SELL"
    )
    parser.add_argument(
        "--type", dest="order_type",
        choices=["MARKET", "LIMIT", "market", "limit"],
        help="Order type: MARKET or LIMIT"
    )
    parser.add_argument(
        "--quantity", type=float, help="Order quantity (must be > 0)"
    )
    parser.add_argument(
        "--price", type=float, default=None,
        help="Limit price — required for LIMIT orders"
    )
    parser.add_argument(
        "--interactive", action="store_true",
        help="Step-by-step guided order entry"
    )
    parser.add_argument(
        "--dry-run", action="store_true", dest="dry_run",
        help="Validate and preview the order payload without submitting"
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Interactive prompt helpers
# ---------------------------------------------------------------------------

def _prompt(label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"  {label}{suffix}: ").strip()
    except EOFError:
        _abort("No input received.")
    return val or (default or "")


def _prompt_float(label: str) -> float:
    while True:
        raw = _prompt(label)
        try:
            return float(raw)
        except ValueError:
            print(f"  [!] Enter a valid number.")


def _abort(msg: str) -> None:
    print(f"\n  {msg}\n", file=sys.stderr)
    sys.exit(1)


def collect_interactive() -> tuple[str, str, str, float, float | None]:
    """Walk the user through order entry. Returns (symbol, side, order_type, quantity, price)."""
    print()
    symbol = _prompt("Symbol (e.g. BTCUSDT)").upper()
    side = _prompt("Side [BUY/SELL]").upper()
    order_type = _prompt("Order Type [MARKET/LIMIT]").upper()

    quantity = _prompt_float("Quantity")

    price: float | None = None
    if order_type == "LIMIT":
        price = _prompt_float("Limit Price")

    return symbol, side, order_type, quantity, price


# ---------------------------------------------------------------------------
# Confirmation + dry-run display
# ---------------------------------------------------------------------------

def confirm_order(symbol: str, side: str, order_type: str, quantity: float, price: float | None) -> bool:
    price_str = f"{price:.2f}" if price is not None else "MARKET"
    print(
        f"\n  Order Summary\n"
        f"  {'─' * 35}\n"
        f"  Symbol     : {symbol}\n"
        f"  Side       : {side}\n"
        f"  Type       : {order_type}\n"
        f"  Quantity   : {quantity}\n"
        f"  Price      : {price_str}\n"
    )
    try:
        answer = input("  Confirm order submission? [y/N]: ").strip().lower()
    except EOFError:
        return False
    return answer == "y"


def print_dry_run(payload: dict) -> None:
    print("\n  DRY RUN — order payload (not submitted)")
    print(f"  {'─' * 35}")
    for k, v in payload.items():
        print(f"  {k:<15}: {v}")
    print(f"  {'─' * 35}")
    print("  DRY RUN - No order was submitted.\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    if args.interactive:
        symbol, side, order_type, quantity, price = collect_interactive()
    else:
        # All four flags required in direct mode
        missing = [f for f, v in [
            ("--symbol", args.symbol),
            ("--side", args.side),
            ("--type", args.order_type),
            ("--quantity", args.quantity),
        ] if v is None]
        if missing:
            _abort(f"Missing required arguments: {', '.join(missing)}. Use --interactive for guided entry.")

        symbol, side, order_type = normalize_inputs(args.symbol, args.side, args.order_type)
        quantity = args.quantity
        price = args.price

    try:
        validate_order(symbol, side, order_type, quantity, price)
    except OrderValidationError as exc:
        logger.info("Validation failed: %s", exc)  # file-only; _abort prints to stderr
        _abort(str(exc))

    if args.dry_run:
        payload = build_dry_run_payload(symbol, side, order_type, quantity, price)
        print_dry_run(payload)
        logger.info("Dry run: %s %s %s qty=%s price=%s", order_type, symbol, side, quantity, price)
        return

    if not confirm_order(symbol, side, order_type, quantity, price):
        print("\n  Order cancelled.\n")
        return

    try:
        client = build_client()
    except ClientInitError as exc:
        _abort(str(exc))

    try:
        if order_type == "MARKET":
            order = place_market_order(client, symbol, side, quantity)
        else:
            order = place_limit_order(client, symbol, side, quantity, price)
    except OrderPlacementError as exc:
        _abort(f"Order failed: {exc}")

    print(format_order_summary(order, order_type))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Operation cancelled by user.\n")
        sys.exit(0)
