import os, time, requests, threading
from http.server import HTTPServer, BaseHTTPRequestHandler

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), H).serve_forever(), daemon=True).start()

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
chat_id = None
last_alert = 0

def send(text):
    if chat_id:
        requests.post(f"{API}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=20)

def get_data():
    r = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": "BTCUSDT", "interval": "15m", "limit": 100}, timeout=20)
    closes = [float(x[4]) for x in r.json()]
    price = closes[-1]
    def ema(data, n):
        k = 2 / (n + 1); e = data[0]
        for v in data[1:]: e = v * k + e * (1 - k)
        return e
    gains, losses = [], []
    for i in range(1, 15):
        d = closes[-i] - closes[-i-1]
        gains.append(max(d, 0)); losses.append(max(-d, 0))
    rs = (sum(gains)/14) / ((sum(losses)/14) or 0.000001)
    rsi = 100 - 100 / (1 + rs)
    return price, ema(closes, 9), ema(closes, 21), rsi

def signal_text():
    price, e9, e21, rsi = get_data()
    if e9 > e21 and 50 < rsi < 65:
        action = "شراء محتمل"
        extra = f"هدف تقريبي: {price*1.01:,.0f}\nوقف تقريبي: {price*0.995:,.0f}"
    elif e9 < e21 and rsi <= 40:
        action = "انتظار، الاتجاه نازل وRSI منخفض، لا تشتري ولا تبيع"
        extra = "ما في هدف ولا وقف، لأن ما في دخول"
    elif e9 < e21 and 40 < rsi < 50:
        action = "اتجاه نازل، لا تشتري"
        extra = "ما في هدف ولا وقف، لأن ما في دخول"
    else:
        action = "انتظار، ما في إشارة واضحة"
        extra = "ما في هدف ولا وقف، لأن ما في دخول"
    return (f"BTCUSDT\nالسعر: {price:,.0f}\nRSI: {rsi:.1f}\n"
            f"EMA9: {e9:,.0f}\nEMA21: {e21:,.0f}\nالإشارة: {action}\n{extra}\n"
            "هذه مو ضمان ربح، لا تدخل بكل حسابك.")

def watcher():
    global last_alert
    while True:
        try:
            if chat_id and time.time() - last_alert > 3600:
                price, e9, e21, rsi = get_data()
                if e9 > e21 and 50 < rsi < 65:
                    send("تنبيه شراء محتمل:\n" + signal_text())
                    last_alert = time.time()
        except Exception as e:
            print(e)
        time.sleep(300)

threading.Thread(target=watcher, daemon=True).start()
offset = None
print("Bot started")
while True:
    try:
        r = requests.get(f"{API}/getUpdates", params={"timeout": 30, "offset": offset}, timeout=40)
        for u in r.json().get("result", []):
            offset = u["update_id"] + 1
            msg = u.get("message", {})
            chat_id = msg.get("chat", {}).get("id", chat_id)
            text = msg.get("text", "")
            if text == "/start":
                send("اشتغل البوت. ارسل /signal عشان أحلل BTC الآن، وبنبهك لو ظهرت إشارة شراء محتملة.")
            elif text == "/signal":
                send(signal_text())
    except Exception as e:
        print(e); time.sleep(5)