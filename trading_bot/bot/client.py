import os
import time
import hmac
import hashlib
import requests
from urllib.parse import urlencode
from bot.logging_config import logger

class BinanceAPIException(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Binance API Error {status_code}: {message}")


class BinanceFuturesClient:
    # Binance Futures Testnet — new URL as of 2025; old URL (testnet.binancefuture.com)
    # now redirects to the main binance.com login page.
    BASE_URL = "https://testnet.binancefuture.com"

    def __init__(self, api_key: str = None, api_secret: str = None, use_testnet: bool = True):
        # Strip whitespace/newlines — a common cause of -2015 when keys are
        # copy-pasted with trailing spaces or newlines inside .env
        raw_key = api_key or os.getenv("BINANCE_API_KEY", "")
        raw_secret = api_secret or os.getenv("BINANCE_API_SECRET", "")
        self.api_key = raw_key.strip()
        self.api_secret = raw_secret.strip()

        if not self.api_key or not self.api_secret:
            raise ValueError("API Key and Secret must be provided or set in environment variables.")

        self.session = requests.Session()
        self.session.headers.update({
            "X-MBX-APIKEY": self.api_key
        })
        
        self.time_offset = 0
        self._exchange_info = None
        self._sync_time()

    def _sync_time(self):
        """
        Synchronizes local clock with Binance Futures server time to prevent timestamp errors.
        """
        try:
            url = f"{self.BASE_URL}/fapi/v1/time"
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            server_time = r.json()["serverTime"]
            local_time = int(time.time() * 1000)
            self.time_offset = server_time - local_time
            logger.info(f"Time synchronized. Local offset: {self.time_offset}ms")
        except Exception as e:
            logger.warning(f"Failed to synchronize server time: {e}. Defaulting offset to 0.")
            self.time_offset = 0

    def get_exchange_info(self) -> dict:
        """
        Fetches and caches the exchange rules and symbol parameters.
        """
        if self._exchange_info is not None:
            return self._exchange_info
        
        try:
            url = f"{self.BASE_URL}/fapi/v1/exchangeInfo"
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            self._exchange_info = r.json()
            return self._exchange_info
        except Exception as e:
            logger.error(f"Failed to fetch exchange info: {e}")
            raise Exception(f"Failed to connect to exchange info: {e}")

    def get_symbol_info(self, symbol: str) -> dict:
        """
        Helper method to get details for a specific trading symbol.
        """
        exchange_info = self.get_exchange_info()
        symbols = exchange_info.get("symbols", [])
        for sym_info in symbols:
            if sym_info["symbol"] == symbol.upper():
                return sym_info
        return None

    def _generate_signature(self, query_string: str) -> str:
        """
        Generates HMAC SHA256 signature for Binance API.
        """
        return hmac.new(
            self.api_secret.encode("utf-8"),
            msg=query_string.encode("utf-8"),
            digestmod=hashlib.sha256
        ).hexdigest()

    def validate_keys(self) -> tuple[bool, str]:
        """
        Validates API keys by hitting the account endpoint.
        Returns (True, account_info_dict) on success or (False, error_message) on failure.
        """
        try:
            result = self._request("GET", "/fapi/v2/balance", signed=True)
            return True, result
        except BinanceAPIException as e:
            hints = {
                -2015: "Keys are invalid or not from testnet.binancefuture.com. Regenerate them at https://testnet.binancefuture.com",
                -1109: "Account not found. Keys must be from the Futures Testnet, not the main site or Spot Testnet.",
                -2014: "API key format is wrong (bad format).",
            }
            hint = hints.get(e.status_code, "Check that the key has Futures trading enabled and no IP restriction.")
            return False, f"Key validation failed ({e.status_code}): {e.message}\n→ Hint: {hint}"
        except Exception as e:
            return False, f"Key validation failed (network error): {e}"

    def _request(self, method: str, endpoint: str, signed: bool = False, params: dict = None):
        """
        Internal method to make HTTP requests with explicit query string construction.
        """
        if params is None:
            params = {}

        # Remove None values
        params = {k: v for k, v in params.items() if v is not None}

        if signed:
            # Add timestamp including synchronisation offset
            params["timestamp"] = int(time.time() * 1000) + self.time_offset

        # Build query string
        query_string = urlencode(params)

        if signed:
            signature = self._generate_signature(query_string)
            query_string = f"{query_string}&signature={signature}"

        # Construct final URL with the query parameters to avoid formatting issues
        url = f"{self.BASE_URL}{endpoint}"
        if query_string:
            url = f"{url}?{query_string}"

        # Mask sensitive details in log
        logged_params = params.copy()
        logger.info(f"API Request: {method} {self.BASE_URL}{endpoint} | Params: {logged_params}")

        try:
            if method.upper() == "GET":
                response = self.session.get(url)
            elif method.upper() == "POST":
                response = self.session.post(url)
            elif method.upper() == "DELETE":
                response = self.session.delete(url)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            # Safe json parsing
            try:
                response_data = response.json()
            except ValueError:
                response_data = {"msg": response.text, "code": response.status_code}

            if response.status_code != 200:
                error_msg = response_data.get("msg", "Unknown error")
                error_code = response_data.get("code", response.status_code)
                logger.error(f"API Response Error {error_code}: {error_msg} | Request URL: {url}")
                raise BinanceAPIException(error_code, error_msg)

            logger.info(f"API Response OK: {response_data}")
            return response_data

        except requests.exceptions.RequestException as e:
            logger.error(f"Network error during API Request: {e}")
            raise Exception(f"Network failure: {e}")

    def place_order(self, symbol: str, side: str, order_type: str, quantity: float, price: float = None, stop_price: float = None, time_in_force: str = "GTC"):
        """
        Places an order on Binance Futures.
        """
        endpoint = "/fapi/v1/order"
        
        # Quantity and price need to be passed as strings to prevent float representation errors.
        # Format mapping should ideally run before client invokation.
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": quantity
        }

        if order_type.upper() == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force
            
        elif order_type.upper() in ["STOP", "STOP_MARKET"]:
            params["stopPrice"] = stop_price
            if order_type.upper() == "STOP":
                params["price"] = price
                params["timeInForce"] = time_in_force

        return self._request("POST", endpoint, signed=True, params=params)
