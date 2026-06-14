from decimal import Decimal
import logging

logger = logging.getLogger("trading_bot")

class ValidationError(Exception):
    pass

def validate_symbol(symbol: str) -> str:
    symbol = symbol.upper().strip()
    if not symbol:
        raise ValidationError("Symbol cannot be empty.")
    if len(symbol) < 3:
        raise ValidationError("Symbol must be at least 3 characters long.")
    return symbol

def validate_side(side: str) -> str:
    side = side.upper().strip()
    if side not in ["BUY", "SELL"]:
        raise ValidationError("Side must be either 'BUY' or 'SELL'.")
    return side

def validate_order_type(order_type: str) -> str:
    order_type = order_type.upper().strip()
    valid_types = ["MARKET", "LIMIT", "STOP", "STOP_MARKET"]
    if order_type not in valid_types:
        raise ValidationError(f"Order type must be one of {valid_types}.")
    return order_type

def validate_quantity(quantity: float) -> float:
    try:
        qty = float(quantity)
    except ValueError:
        raise ValidationError("Quantity must be a number.")
    if qty <= 0:
        raise ValidationError("Quantity must be greater than zero.")
    return qty

def validate_price(price: float, order_type: str) -> float:
    if order_type in ["LIMIT", "STOP"]:
        if price is None:
            raise ValidationError(f"Price is required for {order_type} orders.")
        try:
            p = float(price)
        except ValueError:
            raise ValidationError("Price must be a number.")
        if p <= 0:
            raise ValidationError("Price must be greater than zero.")
        return p
    return None

def validate_stop_price(stop_price: float, order_type: str) -> float:
    if order_type in ["STOP", "STOP_MARKET"]:
        if stop_price is None:
            raise ValidationError(f"Stop price is required for {order_type} orders.")
        try:
            sp = float(stop_price)
        except ValueError:
            raise ValidationError("Stop price must be a number.")
        if sp <= 0:
            raise ValidationError("Stop price must be greater than zero.")
        return sp
    return None

def format_precision(value: float, precision_step: str) -> str:
    """
    Format a value to match the step/tick size precision rules of Binance.
    Example: format_precision(0.00532, "0.001") -> "0.005"
    """
    if not precision_step:
        return str(value)
    
    try:
        dec_val = Decimal(str(value))
        dec_step = Decimal(precision_step)
        
        # Keep remainder check clean
        remainder = dec_val % dec_step
        dec_val = dec_val - remainder
        
        # Calculate number of decimals based on the step size
        step_str = precision_step.rstrip('0')
        if '.' in step_str:
            decimals = len(step_str.split('.')[1])
        else:
            decimals = 0
            
        return f"{dec_val:.{decimals}f}"
    except Exception as e:
        logger.warning(f"Error formatting precision for {value} with step {precision_step}: {e}")
        return str(value)

def validate_with_filters(symbol_info: dict, side: str, order_type: str, quantity: float, price: float = None, stop_price: float = None) -> tuple:
    """
    Performs comprehensive symbol filter validation (LOT_SIZE, PRICE_FILTER, MIN_NOTIONAL) 
    using parameters from the exchange's market configuration.
    """
    filters = symbol_info.get("filters", [])
    price_filter = next((f for f in filters if f["filterType"] == "PRICE_FILTER"), None)
    lot_size_filter = next((f for f in filters if f["filterType"] == "LOT_SIZE"), None)
    min_notional_filter = next((f for f in filters if f["filterType"] == "MIN_NOTIONAL"), None)

    # 1. LOT_SIZE (Quantity)
    if lot_size_filter:
        step_size = lot_size_filter["stepSize"]
        min_qty = float(lot_size_filter["minQty"])
        max_qty = float(lot_size_filter["maxQty"])
        
        if quantity < min_qty:
            raise ValidationError(f"Quantity {quantity} is less than minimum allowed: {min_qty} for lot size.")
        if quantity > max_qty:
            raise ValidationError(f"Quantity {quantity} is greater than maximum allowed: {max_qty} for lot size.")
            
        formatted_qty = format_precision(quantity, step_size)
    else:
        formatted_qty = str(quantity)

    # 2. PRICE_FILTER (Limit Price)
    formatted_price = None
    if order_type in ["LIMIT", "STOP"]:
        if price is None:
            raise ValidationError(f"Price is required for {order_type} orders.")
        
        if price_filter:
            tick_size = price_filter["tickSize"]
            min_price = float(price_filter["minPrice"])
            max_price = float(price_filter["maxPrice"])
            
            if price < min_price:
                raise ValidationError(f"Price {price} is less than minimum allowed: {min_price}.")
            if price > max_price:
                raise ValidationError(f"Price {price} is greater than maximum allowed: {max_price}.")
                
            formatted_price = format_precision(price, tick_size)
        else:
            formatted_price = str(price)

    # 3. PRICE_FILTER (Stop Price)
    formatted_stop_price = None
    if order_type in ["STOP", "STOP_MARKET"]:
        if stop_price is None:
            raise ValidationError(f"Stop price is required for {order_type} orders.")
            
        if price_filter:
            tick_size = price_filter["tickSize"]
            min_price = float(price_filter["minPrice"])
            max_price = float(price_filter["maxPrice"])
            
            if stop_price < min_price:
                raise ValidationError(f"Stop price {stop_price} is less than minimum allowed: {min_price}.")
            if stop_price > max_price:
                raise ValidationError(f"Stop price {stop_price} is greater than maximum allowed: {max_price}.")
                
            formatted_stop_price = format_precision(stop_price, tick_size)
        else:
            formatted_stop_price = str(stop_price)

    # 4. MIN_NOTIONAL
    check_price = price or stop_price
    if check_price and min_notional_filter:
        min_notional = float(min_notional_filter.get("notional", 5.0))
        notional_val = float(formatted_qty) * float(check_price)
        if notional_val < min_notional:
            raise ValidationError(
                f"Order notional value ({notional_val:.2f} USDT) is below the minimum allowed ({min_notional} USDT). "
                f"Please increase quantity or price parameters."
            )

    return formatted_qty, formatted_price, formatted_stop_price
