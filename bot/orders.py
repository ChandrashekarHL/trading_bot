from __future__ import annotations

import logging
import time
from typing import Any

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException

from .exceptions import OrderPlacementError

logger = logging.getLogger(__name__)

# Warn if LIMIT price deviates from market by more than this threshold
_PRICE_DEVIATION_WARN_PCT = 5.0


def _fetch_order(client: Client, symbol: str, order_id: int) -> dict[str, Any]:
    """Poll the order status once after submission — used for MARKET fill details."""
    try:
        return client.futures_get_order(symbol=symbol, orderId=order_id)
    except BinanceAPIException as exc:
        logger.warning("Could not fetch order %s after placement: %s", order_id, exc)
        return {}


def _current_mark_price(client: Client, symbol: str) -> float | None:
    """Best-effort mark price fetch for LIMIT deviation check."""
    try:
        resp = client.futures_mark_price(symbol=symbol)
        return float(resp.get("markPrice", 0) or 0) or None
    except Exception:
        return None


def place_market_order(
    client: Client, symbol: str, side: str, quantity: float
) -> dict[str, Any]:
    logger.info("Submitting MARKET order: %s %s qty=%s", symbol, side, quantity)
    t0 = time.perf_counter()

    try:
        resp = client.futures_create_order(
            symbol=symbol,
            side=side,
            type="MARKET",
            quantity=quantity,
        )
    except BinanceAPIException as exc:
        logger.error("API rejected MARKET order: [%s] %s", exc.code, exc.message)
        raise OrderPlacementError(f"[{exc.code}] {exc.message}") from exc
    except BinanceRequestException as exc:
        logger.error("Network error on MARKET order submission: %s", exc)
        raise OrderPlacementError(f"Network error: {exc}") from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Fetch fill details — MARKET orders settle near-instantly on testnet
    order_id = resp.get("orderId")
    filled = _fetch_order(client, symbol, order_id) if order_id else {}
    if filled:
        resp.update(filled)

    logger.info(
        "MARKET order filled: orderId=%s status=%s executedQty=%s avgPrice=%s elapsed=%.1fms",
        resp.get("orderId"),
        resp.get("status"),
        resp.get("executedQty"),
        resp.get("avgPrice"),
        elapsed_ms,
    )
    resp["_elapsed_ms"] = elapsed_ms
    return resp


def place_limit_order(
    client: Client, symbol: str, side: str, quantity: float, price: float
) -> dict[str, Any]:
    logger.info(
        "Submitting LIMIT order: %s %s qty=%s price=%s GTC", symbol, side, quantity, price
    )

    # Non-blocking advisory — doesn't prevent the order
    mark = _current_mark_price(client, symbol)
    if mark and mark > 0:
        deviation = abs(price - mark) / mark * 100
        if deviation > _PRICE_DEVIATION_WARN_PCT:
            logger.warning(
                "LIMIT price %.2f deviates %.1f%% from mark price %.2f",
                price, deviation, mark,
            )

    t0 = time.perf_counter()
    try:
        resp = client.futures_create_order(
            symbol=symbol,
            side=side,
            type="LIMIT",
            quantity=quantity,
            price=str(price),
            timeInForce="GTC",
        )
    except BinanceAPIException as exc:
        logger.error("API rejected LIMIT order: [%s] %s", exc.code, exc.message)
        raise OrderPlacementError(f"[{exc.code}] {exc.message}") from exc
    except BinanceRequestException as exc:
        logger.error("Network error on LIMIT order submission: %s", exc)
        raise OrderPlacementError(f"Network error: {exc}") from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        "LIMIT order created: orderId=%s status=%s elapsed=%.1fms",
        resp.get("orderId"),
        resp.get("status"),
        elapsed_ms,
    )
    resp["_elapsed_ms"] = elapsed_ms
    return resp


def format_order_summary(order: dict[str, Any], order_type: str) -> str:
    elapsed = order.get("_elapsed_ms")
    elapsed_str = f"{elapsed:.1f} ms" if elapsed is not None else "N/A"
    is_market = order_type == "MARKET"

    if is_market:
        header = "ORDER EXECUTED"
        qty_field, qty_val = "Exec Qty", order.get("executedQty", "N/A")
        avg_price = order.get("avgPrice")
        price_label = "Avg Price"
        price_val = f"{float(avg_price):.2f}" if avg_price and float(avg_price) > 0 else "N/A"
        extra_row = None
    else:
        header = "LIMIT ORDER CREATED"
        qty_field, qty_val = "Qty", order.get("origQty", "N/A")
        price_label = "Limit Price"
        price_val = str(order.get("price", "N/A"))
        tif = order.get("timeInForce", "GTC")
        extra_row = f"  │  TIF        : {tif:<26}│"

    lines = [
        "",
        "  ┌─────────────────────────────────────────┐",
        f"  │  {header:<39}│",
        "  ├─────────────────────────────────────────┤",
        f"  │  Order ID   : {str(order.get('orderId', 'N/A')):<26}│",
        f"  │  Symbol     : {order.get('symbol', 'N/A'):<26}│",
        f"  │  Side       : {order.get('side', 'N/A'):<26}│",
        f"  │  {qty_field:<11}: {str(qty_val):<26}│",
        f"  │  {price_label:<11}: {price_val:<26}│",
        f"  │  Status     : {order.get('status', 'N/A'):<26}│",
    ]
    if extra_row:
        lines.append(extra_row)
    lines += [
        f"  │  Exec Time  : {elapsed_str:<26}│",
        "  └─────────────────────────────────────────┘",
        "",
    ]
    return "\n".join(lines)


def build_dry_run_payload(
    symbol: str, side: str, order_type: str, quantity: float, price: float | None
) -> dict[str, Any]:
    """Returns the payload that would be sent — used by --dry-run."""
    payload: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": quantity,
    }
    if order_type == "LIMIT":
        payload["price"] = f"{price:.2f}"
        payload["timeInForce"] = "GTC"
    return payload
