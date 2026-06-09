from __future__ import annotations

import logging
import os

from binance.client import Client
from binance.exceptions import BinanceAPIException

from .exceptions import ClientInitError

logger = logging.getLogger(__name__)

FUTURES_TESTNET_URL = "https://testnet.binancefuture.com"


def build_client() -> Client:
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        raise ClientInitError(
            "BINANCE_API_KEY and BINANCE_API_SECRET must be set in your environment."
        )

    try:
        client = Client(
            api_key=api_key,
            api_secret=api_secret,
            testnet=False,  # testnet flag applies to spot; we override URLs manually
            requests_params={"timeout": 10},
        )
        # Point all futures endpoints at the testnet host
        client.FUTURES_URL = f"{FUTURES_TESTNET_URL}/fapi"
        client.FUTURES_DATA_URL = f"{FUTURES_TESTNET_URL}/futures/data"
        client.FUTURES_COIN_URL = f"{FUTURES_TESTNET_URL}/dapi"

        logger.info("Binance client initialised (testnet=%s)", FUTURES_TESTNET_URL)
        return client

    except BinanceAPIException as exc:
        logger.error("API error during client init: %s", exc)
        raise ClientInitError(f"Failed to connect to Binance: {exc}") from exc
    except Exception as exc:
        logger.error("Unexpected error building client: %s", exc)
        raise ClientInitError(str(exc)) from exc
