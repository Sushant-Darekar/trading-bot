import logging
from binance.client import Client
from binance.exceptions import BinanceAPIException
from flask import Flask, request, render_template_string
import math

class BasicBot:
    def __init__(self, api_key, api_secret, testnet=True):
        self.client = Client(api_key, api_secret, testnet=testnet)
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[logging.FileHandler('trading_bot.log'), logging.StreamHandler()]
        )
        self.symbol_info = {}  # Cache for symbol precision info

    def get_symbol_info(self, symbol):
        """Retrieve and cache symbol's precision info."""
        if symbol not in self.symbol_info:
            try:
                info = self.client.get_symbol_info(symbol)
                if not info:
                    raise ValueError(f"Symbol {symbol} not found")
                self.symbol_info[symbol] = {
                    'quantityPrecision': info['quantityPrecision'],
                    'pricePrecision': info['pricePrecision']
                }
                logging.info(f"Retrieved symbol info for {symbol}: {self.symbol_info[symbol]}")
            except Exception as e:
                logging.error(f"Error fetching symbol info for {symbol}: {e}")
                return None
        return self.symbol_info[symbol]

    def round_to_precision(self, value, precision):
        """Round a value to the specified decimal precision."""
        return round(value, precision)

    def place_market_order(self, symbol, side, quantity):
        try:
            symbol_info = self.get_symbol_info(symbol)
            if not symbol_info:
                return {"error": f"Invalid symbol {symbol}"}
            quantity = self.round_to_precision(quantity, symbol_info['quantityPrecision'])
            logging.info(f"Placing market order: symbol={symbol}, side={side}, quantity={quantity}")
            order = self.client.futures_create_order(
                symbol=symbol,
                side=side.upper(),
                type='MARKET',
                quantity=quantity
            )
            logging.info(f"Order response: {order}")
            return order
        except BinanceAPIException as e:
            logging.error(f"Binance API error: {e}")
            return {"error": str(e)}
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
            return {"error": str(e)}

    def place_limit_order(self, symbol, side, quantity, price):
        try:
            symbol_info = self.get_symbol_info(symbol)
            if not symbol_info:
                return {"error": f"Invalid symbol {symbol}"}
            quantity = self.round_to_precision(quantity, symbol_info['quantityPrecision'])
            price = self.round_to_precision(price, symbol_info['pricePrecision'])
            logging.info(f"Placing limit order: symbol={symbol}, side={side}, quantity={quantity}, price={price}")
            order = self.client.futures_create_order(
                symbol=symbol,
                side=side.upper(),
                type='LIMIT',
                quantity=quantity,
                price=price,
                timeInForce='GTC'
            )
            logging.info(f"Order response: {order}")
            return order
        except BinanceAPIException as e:
            logging.error(f"Binance API error: {e}")
            return {"error": str(e)}
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
            return {"error": str(e)}

    def place_stop_limit_order(self, symbol, side, quantity, price, stop_price):
        try:
            symbol_info = self.get_symbol_info(symbol)
            if not symbol_info:
                return {"error": f"Invalid symbol {symbol}"}
            quantity = self.round_to_precision(quantity, symbol_info['quantityPrecision'])
            price = self.round_to_precision(price, symbol_info['pricePrecision'])
            stop_price = self.round_to_precision(stop_price, symbol_info['pricePrecision'])
            logging.info(f"Placing stop-limit order: symbol={symbol}, side={side}, quantity={quantity}, price={price}, stop_price={stop_price}")
            order = self.client.futures_create_order(
                symbol=symbol,
                side=side.upper(),
                type='STOP',
                quantity=quantity,
                price=price,
                stopPrice=stop_price,
                timeInForce='GTC'
            )
            logging.info(f"Order response: {order}")
            return order
        except BinanceAPIException as e:
            logging.error(f"Binance API error: {e}")
            return {"error": str(e)}
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
            return {"error": str(e)}

    def place_grid_orders(self, symbol, side, quantity, base_price, grid_levels, price_interval):
        try:
            symbol_info = self.get_symbol_info(symbol)
            if not symbol_info:
                return {"error": f"Invalid symbol {symbol}"}
            quantity_per_level = self.round_to_precision(quantity / grid_levels, symbol_info['quantityPrecision'])
            logging.info(f"Placing grid orders: symbol={symbol}, side={side}, total_quantity={quantity}, base_price={base_price}, grid_levels={grid_levels}, price_interval={price_interval}")
            orders = []
            for i in range(grid_levels):
                price = self.round_to_precision(
                    base_price + (i * price_interval if side.upper() == 'SELL' else -i * price_interval),
                    symbol_info['pricePrecision']
                )
                if quantity_per_level <= 0:
                    logging.error(f"Quantity per level {quantity_per_level} is invalid")
                    return {"error": "Quantity per grid level is too small after precision adjustment"}
                order = self.client.futures_create_order(
                    symbol=symbol,
                    side=side.upper(),
                    type='LIMIT',
                    quantity=quantity_per_level,
                    price=price,
                    timeInForce='GTC'
                )
                logging.info(f"Grid order placed: price={price}, quantity={quantity_per_level}, response={order}")
                orders.append(order)
            return {"orders": orders}
        except BinanceAPIException as e:
            logging.error(f"Binance API error: {e}")
            return {"error": str(e)}
        except Exception as e:
            logging.error(f"Unexpected error: {e}")
            return {"error": str(e)}

# Flask app for lightweight frontend
app = Flask(__name__)
bot = None

@app.route('/', methods=['GET', 'POST'])
def index():
    order_result = None
    if request.method == 'POST':
        global bot
        if not bot:
            api_key = request.form.get('api_key')
            api_secret = request.form.get('api_secret')
            bot = BasicBot(api_key, api_secret, testnet=True)

        symbol = request.form.get('symbol', '').upper()
        side = request.form.get('side', '').upper()
        quantity = request.form.get('quantity')
        order_type = request.form.get('order_type')

        try:
            quantity = float(quantity)
            if side not in ['BUY', 'SELL']:
                order_result = {"error": "Invalid side. Must be 'BUY' or 'SELL'."}
            elif order_type == 'market':
                order_result = bot.place_market_order(symbol, side, quantity)
            elif order_type == 'limit':
                price = float(request.form.get('price'))
                order_result = bot.place_limit_order(symbol, side, quantity, price)
            elif order_type == 'stop_limit':
                price = float(request.form.get('price'))
                stop_price = float(request.form.get('stop_price'))
                order_result = bot.place_stop_limit_order(symbol, side, quantity, price, stop_price)
            elif order_type == 'grid':
                base_price = float(request.form.get('base_price'))
                grid_levels = int(request.form.get('grid_levels'))
                price_interval = float(request.form.get('price_interval'))
                order_result = bot.place_grid_orders(symbol, side, quantity, base_price, grid_levels, price_interval)
        except ValueError:
            order_result = {"error": "Invalid input. Ensure quantity, prices, and grid levels are valid numbers."}
        except Exception as e:
            order_result = {"error": str(e)}

    return render_template_string('''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Binance Trading Bot</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; background-color: #f4f4f4; }
                .container { max-width: 600px; margin: auto; padding: 20px; background: white; border-radius: 8px; }
                label { display: block; margin: 10px 0 5px; }
                input, select, button { width: 100%; padding: 8px; margin-bottom: 10px; }
                button { background-color: #28a745; color: white; border: none; cursor: pointer; }
                button:hover { background-color: #218838; }
                .error { color: red; }
                .success { color: green; }
                .result { margin-top: 20px; padding: 10px; border: 1px solid #ddd; }
            </style>
        </head>
        <body>
            <div class="container">
                <h2>Binance Testnet Trading Bot</h2>
                <form method="post">
                    <label>API Key</label>
                    <input type="text" name="api_key" required>
                    <label>API Secret</label>
                    <input type="text" name="api_secret" required>
                    <label>Symbol (e.g., BTCUSDT)</label>
                    <input type="text" name="symbol" required>
                    <label>Side</label>
                    <select name="side" required>
                        <option value="BUY">Buy</option>
                        <option value="SELL">Sell</option>
                    </select>
                    <label>Quantity</label>
                    <input type="number" step="any" name="quantity" required>
                    <label>Order Type</label>
                    <select name="order_type" onchange="toggleFields(this.value)">
                        <option value="market">Market</option>
                        <option value="limit">Limit</option>
                        <option value="stop_limit">Stop-Limit</option>
                        <option value="grid">Grid</option>
                    </select>
                    <div id="limit_fields" style="display: none;">
                        <label>Price</label>
                        <input type="number" step="any" name="price">
                    </div>
                    <div id="stop_limit_fields" style="display: none;">
                        <label>Stop Price</label>
                        <input type="number" step="any" name="stop_price">
                    </div>
                    <div id="grid_fields" style="display: none;">
                        <label>Base Price</label>
                        <input type="number" step="any" name="base_price">
                        <label>Grid Levels</label>
                        <input type="number" name="grid_levels" min="1">
                        <label>Price Interval</label>
                        <input type="number" step="any" name="price_interval">
                    </div>
                    <button type="submit">Place Order</button>
                </form>
                {% if order_result %}
                    <div class="result {{ 'error' if order_result.error else 'success' }}">
                        {% if order_result.error %}
                            <p>Error: {{ order_result.error }}</p>
                        {% else %}
                            {% if order_result.orders %}
                                <p>Grid orders placed successfully!</p>
                                {% for order in order_result.orders %}
                                    <p>Order ID: {{ order.orderId }}</p>
                                    <p>Status: {{ order.status }}</p>
                                    <p>Price: {{ order.price }}</p>
                                    <p>Quantity: {{ order.origQty }}</p>
                                    <hr>
                                {% endfor %}
                            {% else %}
                                <p>Order placed successfully!</p>
                                <p>Order ID: {{ order_result.orderId }}</p>
                                <p>Status: {{ order_result.status }}</p>
                                <p>Executed Quantity: {{ order_result.executedQty }}</p>
                                <p>Original Quantity: {{ order_result.origQty }}</p>
                                <p>Side: {{ order_result.side }}</p>
                                <p>Type: {{ order_result.type }}</p>
                            {% endif %}
                        {% endif %}
                    </div>
                {% endif %}
            </div>
            <script>
                function toggleFields(orderType) {
                    document.getElementById('limit_fields').style.display = 
                        orderType === 'limit' || orderType === 'stop_limit' ? 'block' : 'none';
                    document.getElementById('stop_limit_fields').style.display = 
                        orderType === 'stop_limit' ? 'block' : 'none';
                    document.getElementById('grid_fields').style.display = 
                        orderType === 'grid' ? 'block' : 'none';
                }
            </script>
        </body>
        </html>
    ''', order_result=order_result)

if __name__ == "__main__":
    app.run(debug=True, port=5000)