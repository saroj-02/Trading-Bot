from bot.client import BinanceFuturesClient, BinanceAPIException
from bot.validators import (
    validate_symbol, validate_side, validate_order_type,
    validate_quantity, validate_price, validate_stop_price,
    validate_with_filters, ValidationError
)
from bot.logging_config import logger

def place_order(symbol: str, side: str, order_type: str, quantity: float, price: float = None, stop_price: float = None):
    """
    High-level function to validate input, retrieve exchange specifications, format values,
    and place an order on Binance Futures Testnet.
    """
    try:
        # 1. Basic type/value validation
        valid_symbol = validate_symbol(symbol)
        valid_side = validate_side(side)
        valid_type = validate_order_type(order_type)
        valid_qty = validate_quantity(quantity)
        valid_price = validate_price(price, valid_type)
        valid_stop_price = validate_stop_price(stop_price, valid_type)

        # 2. Initialize Binance Client
        client = BinanceFuturesClient()

        # 3. Retrieve symbol constraints from the exchange
        symbol_info = client.get_symbol_info(valid_symbol)
        if symbol_info:
            logger.info(f"Loaded exchange constraints for {valid_symbol}.")
            # Format and validate parameters using exchange rules
            formatted_qty, formatted_price, formatted_stop_price = validate_with_filters(
                symbol_info, valid_side, valid_type, valid_qty, valid_price, valid_stop_price
            )
        else:
            logger.warning(f"Could not load constraints for symbol {valid_symbol}. Using fallback raw parameters.")
            formatted_qty = str(valid_qty)
            formatted_price = str(valid_price) if valid_price is not None else None
            formatted_stop_price = str(valid_stop_price) if valid_stop_price is not None else None

        # 4. Formulate request summary
        req_summary = (
            f"Type: {valid_type} | "
            f"Symbol: {valid_symbol} | Side: {valid_side} | Qty: {formatted_qty}"
        )
        if formatted_price:
            req_summary += f" | Price: {formatted_price}"
        if formatted_stop_price:
            req_summary += f" | Stop Price: {formatted_stop_price}"
            
        logger.info(f"Request: {req_summary}")
        print(f"\n[ORDER REQUEST SUMMARY]\n{req_summary}\n")

        # 5. Place Order via Client
        # Note: We pass the formatted strings directly to preserve precision and prevent scientific notation
        response = client.place_order(
            symbol=valid_symbol,
            side=valid_side,
            order_type=valid_type,
            quantity=formatted_qty,
            price=formatted_price,
            stop_price=formatted_stop_price
        )

        # 6. Extract response details
        order_id = response.get("orderId")
        status = response.get("status")
        executed_qty = response.get("executedQty", "0.0")
        avg_price = response.get("avgPrice", "0.0")
        
        # Fallback to check other fields if empty (e.g. some order types return cumQty/price)
        if not avg_price or float(avg_price) == 0.0:
            avg_price = response.get("price", "0.0")

        # 7. Formulate success details
        success_msg = (
            f"Order successfully executed!\n"
            f"----------------------------------------\n"
            f"Order ID:      {order_id}\n"
            f"Status:        {status}\n"
            f"Executed Qty:  {executed_qty}\n"
            f"Average Price: {avg_price}\n"
            f"----------------------------------------"
        )
        
        logger.info(f"Order Placement Success - ID: {order_id} | Status: {status} | AvgPrice: {avg_price}")
        return True, success_msg

    except ValidationError as e:
        error_msg = f"Validation Error: {str(e)}"
        logger.error(error_msg)
        return False, error_msg
        
    except BinanceAPIException as e:
        error_msg = f"Binance API Error {e.status_code}: {e.message}"
        # Error is logged in client, we propagate the user-facing message
        return False, error_msg
        
    except Exception as e:
        error_msg = f"Unexpected Error: {str(e)}"
        logger.error(error_msg)
        return False, error_msg
