class OrderValidationError(ValueError):
    """Raised when CLI order parameters fail local validation."""


class OrderPlacementError(RuntimeError):
    """Raised when Binance rejects or fails to process an order."""


class ClientInitError(RuntimeError):
    """Raised when the Binance client cannot be initialised (bad creds, unreachable)."""
