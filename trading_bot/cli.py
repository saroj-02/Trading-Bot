import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from dotenv import load_dotenv

from bot.orders import place_order
from bot.client import BinanceFuturesClient, BinanceAPIException

# Load environment variables from .env file
load_dotenv()

app = typer.Typer(
    help="Binance Futures Testnet Trading Bot CLI. Supports both command-line arguments and an interactive wizard.",
    add_completion=False
)
console = Console()

def run_interactive_wizard(symbol=None, side=None, order_type=None, quantity=None, price=None, stop_price=None):
    """
    Guides the user through placing an order using interactive prompts.
    """
    console.print(Panel(
        "[bold green]Binance Futures Testnet Trading Bot - Interactive Wizard[/bold green]\n"
        "[dim]Enter the details below to construct and submit your order.[/dim]",
        border_style="green"
    ))

    # 1. Prompt Symbol
    if not symbol:
        symbol = Prompt.ask("[bold cyan]Enter trading pair symbol[/bold cyan]", default="BTCUSDT").upper().strip()
    else:
        console.print(f"[bold cyan]Symbol:[/bold cyan] {symbol}")

    # 2. Prompt Side
    if not side:
        side = Prompt.ask(
            "[bold cyan]Select side[/bold cyan]", 
            choices=["BUY", "SELL"], 
            default="BUY"
        ).upper().strip()
    else:
        console.print(f"[bold cyan]Side:[/bold cyan] {side}")

    # 3. Prompt Order Type
    if not order_type:
        order_type = Prompt.ask(
            "[bold cyan]Select order type[/bold cyan]", 
            choices=["MARKET", "LIMIT", "STOP", "STOP_MARKET"], 
            default="MARKET"
        ).upper().strip()
    else:
        console.print(f"[bold cyan]Order Type:[/bold cyan] {order_type}")

    # 4. Prompt Quantity
    if not quantity:
        while True:
            qty_str = Prompt.ask("[bold cyan]Enter quantity[/bold cyan] (e.g. 0.005)").strip()
            try:
                quantity = float(qty_str)
                if quantity > 0:
                    break
                console.print("[bold red]Quantity must be greater than zero.[/bold red]")
            except ValueError:
                console.print("[bold red]Quantity must be a valid number.[/bold red]")
    else:
        console.print(f"[bold cyan]Quantity:[/bold cyan] {quantity}")

    # 5. Prompt Price (LIMIT, STOP)
    if order_type in ["LIMIT", "STOP"] and not price:
        while True:
            price_str = Prompt.ask(f"[bold cyan]Enter limit price[/bold cyan] for {order_type}").strip()
            try:
                price = float(price_str)
                if price > 0:
                    break
                console.print("[bold red]Price must be greater than zero.[/bold red]")
            except ValueError:
                console.print("[bold red]Price must be a valid number.[/bold red]")
    elif price:
        console.print(f"[bold cyan]Limit Price:[/bold cyan] {price}")

    # 6. Prompt Stop Price (STOP, STOP_MARKET)
    if order_type in ["STOP", "STOP_MARKET"] and not stop_price:
        while True:
            stop_str = Prompt.ask(f"[bold cyan]Enter stop price[/bold cyan] for {order_type}").strip()
            try:
                stop_price = float(stop_str)
                if stop_price > 0:
                    break
                console.print("[bold red]Stop price must be greater than zero.[/bold red]")
            except ValueError:
                console.print("[bold red]Stop price must be a valid number.[/bold red]")
    elif stop_price:
        console.print(f"[bold cyan]Stop Price:[/bold cyan] {stop_price}")

    # Confirmation
    summary_text = (
        f"[bold]Symbol:[/bold]      {symbol}\n"
        f"[bold]Side:[/bold]        {side}\n"
        f"[bold]Order Type:[/bold]  {order_type}\n"
        f"[bold]Quantity:[/bold]    {quantity}"
    )
    if price:
        summary_text += f"\n[bold]Limit Price:[/bold] {price}"
    if stop_price:
        summary_text += f"\n[bold]Stop Price:[/bold]  {stop_price}"

    console.print("\n")
    console.print(Panel(summary_text, title="[bold yellow]Order Summary Confirmation[/bold yellow]", border_style="yellow"))

    confirm = typer.confirm("Do you want to submit this order to Binance Futures Testnet?", default=True)
    if not confirm:
        console.print("[bold yellow]Order submission cancelled.[/bold yellow]")
        raise typer.Exit()

    return symbol, side, order_type, quantity, price, stop_price


@app.command()
def order(
    symbol: str = typer.Option(None, "--symbol", "-s", help="Trading pair symbol (e.g., BTCUSDT)"),
    side: str = typer.Option(None, "--side", help="Order side: BUY or SELL"),
    order_type: str = typer.Option(None, "--type", "-t", help="Order type: MARKET, LIMIT, STOP, STOP_MARKET"),
    quantity: float = typer.Option(None, "--quantity", "-q", help="Order quantity"),
    price: float = typer.Option(None, "--price", "-p", help="Order price (Required for LIMIT and STOP)"),
    stop_price: float = typer.Option(None, "--stop-price", help="Stop price (Required for STOP and STOP_MARKET)")
):
    """
    Places an order on Binance Futures Testnet (USDT-M). 
    If options are missing or the command is run without options, an interactive wizard will prompt you.
    """
    # ── 0. Validate API keys before anything else ──────────────────────────
    try:
        _client = BinanceFuturesClient()
        key_ok, key_result = _client.validate_keys()
        if not key_ok:
            console.print(Panel(
                f"[bold red]API Key Validation Failed[/bold red]\n\n{key_result}\n\n"
                "[dim]Update your keys in [bold].env[/bold] and try again.[/dim]",
                title="[bold red]Authentication Error[/bold red]",
                border_style="red"
            ))
            raise typer.Exit(code=1)
    except ValueError as e:
        console.print(Panel(
            f"[bold red]{e}[/bold red]\n"
            "[dim]Make sure BINANCE_API_KEY and BINANCE_API_SECRET are set in your [bold].env[/bold] file.[/dim]",
            title="[bold red]Configuration Error[/bold red]",
            border_style="red"
        ))
        raise typer.Exit(code=1)

    # Check if we should activate interactive mode
    is_interactive = (symbol is None or side is None or order_type is None or quantity is None)
    
    if is_interactive:
        symbol, side, order_type, quantity, price, stop_price = run_interactive_wizard(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price
        )
    else:
        # Standard non-interactive flow
        console.print(Panel.fit(f"[bold blue]Initiating {order_type} Order[/bold blue]", border_style="blue"))
    
    # Place Order
    success, message = place_order(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price
    )
    
    if success:
        console.print(Panel(message, title="[bold green]Success[/bold green]", border_style="green"))
    else:
        console.print(Panel(message, title="[bold red]Error[/bold red]", border_style="red"))

if __name__ == "__main__":
    app()
