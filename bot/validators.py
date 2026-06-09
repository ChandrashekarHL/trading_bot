from __future__ import annotations

from .exceptions import OrderValidationError

SUPPORTED_SIDES = {"BUY", "SELL"}
SUPPORTED_TYPES = {"MARKET", "LIMIT"}


def normalize_inputs(
    symbol: str, side: str, order_type: str
) -> tuple[str, str, str]:
    """Uppercase normalisation — lets users type 'buy', 'market', etc."""
    return symbol.upper().strip(), side.upper().strip(), order_type.upper().strip()


def validate_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None,
) -> None:
    # Binance symbols can include digits (e.g. 1000PEPEUSDT)
    if not symbol or not symbol.isalnum():
        raise OrderValidationError(f"Invalid symbol '{symbol}'. Expected an alphanumeric pair, e.g. BTCUSDT.")

    if side not in SUPPORTED_SIDES:
        raise OrderValidationError(f"Unsupported side '{side}'. Allowed values: BUY, SELL.")

    if order_type not in SUPPORTED_TYPES:
        raise OrderValidationError(f"Unsupported order type '{order_type}'. Allowed values: MARKET, LIMIT.")

    if quantity <= 0:
        raise OrderValidationError("Quantity must be greater than zero.")

    if order_type == "LIMIT":
        if price is None:
            raise OrderValidationError("LIMIT orders require a valid price (--price).")
        if price <= 0:
            raise OrderValidationError("Price must be greater than zero.")
