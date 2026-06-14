# Binance Futures Testnet Trading Bot

A high-performance Python CLI application for placing orders on the Binance Futures Testnet (USDT-M). This project uses direct REST API calls with custom HMAC SHA256 signing to demonstrate direct cryptographic integration rather than relying on heavy wrapper libraries.

## Core Features
* **Order Types:** Places `MARKET` and `LIMIT` orders on Binance Futures Testnet.
* **Side Support:** Supports both `BUY` and `SELL` sides.
* **Exchange Rule Filtering:** Fetches symbol filters dynamically from `/fapi/v1/exchangeInfo` and performs automated parameter validations and decimal precision formatting (`LOT_SIZE`, `PRICE_FILTER`, and `MIN_NOTIONAL` requirements).
* **Clock Skew Sync:** Queries server time from `/fapi/v1/time` during client initialization to calculate clock offset, neutralizing potential `-1021 INVALID_TIMESTAMP` issues.
* **Strict Auditing Logs:** Writes API requests, parameters, response payloads, and exception traces to `trading_bot.log`.
* **Bonus - Enhanced CLI Wizard:** Supports a step-by-step interactive wizard using `Rich` prompts for simple parameter inputs and confirmation menus.
* **Bonus - Stop-Limit Orders:** Implements `STOP` (Stop-Limit) and `STOP_MARKET` order types.

---

## Setup Instructions

### 1. Navigate to Project Directory
```bash
cd trading_bot
```

### 2. Create and Activate a Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure API Credentials
Create a `.env` file from the example:
```bash
cp .env.example .env
```
Open `.env` and fill in your Binance Futures Testnet API Credentials:
```env
BINANCE_API_KEY=your_real_testnet_api_key
BINANCE_API_SECRET=your_real_testnet_api_secret
```

---

## How to Run Examples

### Option A: Interactive CLI Wizard (Recommended)
Launch the wizard by running `cli.py` with no arguments:
```bash
python cli.py
```
This launches a guided prompts UI where you can choose symbols, select BUY/SELL side and order types, type quantity, and review a summary card before confirming placement.

### Option B: Command Line Arguments
You can specify the options directly on the terminal command line.

#### 1. Market Order (BUY)
Places a market order to buy 0.002 BTC:
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002
```

#### 2. Limit Order (BUY)
Places a limit order to buy 0.002 BTC at $60,000:
```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 60000
```

#### 3. Stop-Limit Order (BUY)
Places a stop-limit order. When the price hits $59,000, a limit order at $59,500 will be triggered:
```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP --quantity 0.002 --price 59500 --stop-price 59000
```

---

## Assumptions & Architecture Decisions

1. **REST Signature Assembly:** To avoid discrepancies, request dictionaries are explicitly formatted into a single query string first, signed, and then the signature is appended directly to the URL. This guarantees that `requests` library cannot silently re-order parameters during HTTP session serialization.
2. **Dynamic Formatting:** Floating point numbers are formatted to string decimals based on the symbol's `stepSize` and `tickSize` parameters retrieved from the exchange. This prevents floating-point serialization bugs (e.g. `1e-05`) and rules out "LOT_SIZE" or "PRICE_FILTER" rejection errors.
3. **Dual Console and File Logging:** The CLI utilizes a dual logging pipeline: standard validation messages and receipt panels are styled and rendered on stdout using `rich` console panels, while raw request payloads, endpoints, timestamps, and error responses are preserved in `trading_bot.log`.
4. **Time In Force:** Defaulted to `GTC` (Good Till Cancel) for LIMIT and STOP-limit orders as standard for USDT-M futures contracts.
