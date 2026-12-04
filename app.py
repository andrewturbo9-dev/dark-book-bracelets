import json
import os
import threading
import time
import urllib.parse
import urllib.request
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

# === НАЛАШТУВАННЯ МАГАЗИНУ ТА TELEGRAM ===
SHOP_NAME = "Dark Book Bracelets"
TELEGRAM_CHANNEL_URL = "https://t.me/+SVSDtxog-UxlODIy"
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8942336507:AAGVj-dRvEFx0O4D6iDV7IdyLSxqsG_HYjs")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "6083332045")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "")

PRODUCTS = [
    {
        "id": 1,
        "name": "Глибокий Гранат",
        "description": "Насичений темно-бордовий блиск, що надає образу статусності та глибини.",
        "price": 450,
        "image": "images/garnet.jpg",
    },
    {
        "id": 2,
        "name": "Кракелюр Онікс",
        "description": "Фактурні намистини з ефектом кракелюру та акцентом із чорної лави.",
        "price": 420,
        "image": "images/crackle.jpg",
    },
    {
        "id": 3,
        "name": "Місячний Іній (№32)",
        "description": "Ніжні білі матові скляні намистини — ідеальні соло або для поєднання в сетах.",
        "price": 380,
        "image": "images/white.jpg",
    },
    {
        "id": 4,
        "name": "Смарагдовий Котяче Око",
        "description": "Глибокий бірюзово-смарагдовий перелив, який ефектно грає на світлі.",
        "price": 480,
        "image": "images/emerald.jpg",
    },
]


def tg_api_request(method: str, params: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    payload = urllib.parse.urlencode(params or {}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    with urllib.request.urlopen(req, timeout=35) as response:
        return json.loads(response.read().decode("utf-8"))


def resolve_bot_username() -> str:
    global BOT_USERNAME
    if BOT_USERNAME:
        return BOT_USERNAME.lstrip("@")
    for _ in range(5):
        try:
            res = tg_api_request("getMe")
            if res.get("ok"):
                username = (res.get("result") or {}).get("username", "")
                if username:
                    BOT_USERNAME = username
                    return username
        except Exception as e:
            print(f"Не вдалося отримати username бота: {e}")
        time.sleep(3)
    return ""


def get_bot_link(start_param: str = "") -> str:
    username = BOT_USERNAME.lstrip("@")
    if username:
        if start_param:
            return f"https://t.me/{username}?start={urllib.parse.quote(start_param)}"
        return f"https://t.me/{username}"
    return TELEGRAM_CHANNEL_URL


def send_telegram_message(chat_id, text: str, reply_markup: dict | None = None) -> bool:
    params = {
        "chat_id": str(chat_id),
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        params["reply_markup"] = json.dumps(reply_markup)

    try:
        result = tg_api_request("sendMessage", params)
        return result.get("ok", False)
    except Exception as e:
        print(f"Помилка відправки в Telegram: {e}")
        return False


def answer_callback_query(callback_query_id: str, text: str = "") -> None:
    try:
        params = {"callback_query_id": callback_query_id}
        if text:
            params["text"] = text
        tg_api_request("answerCallbackQuery", params)
    except Exception as e:
        print(f"Помилка відповіді на callback: {e}")


def format_catalog_text() -> str:
    lines = [f"📿 <b>Асортимент {SHOP_NAME}:</b>\n"]
    for item in PRODUCTS:
        lines.append(
            f"• <b>{item['name']}</b> — {item['price']} грн\n"
            f"  <i>{item['description']}</i>"
        )
    lines.append("\nОберіть, що відкрити далі:")
    return "\n".join(lines)


def choice_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "📿 Асортимент", "callback_data": "show_catalog"},
                {"text": "📣 ТГ-канал", "url": TELEGRAM_CHANNEL_URL},
            ]
        ]
    }


def poll_bot_updates():
    resolve_bot_username()
    offset = 0
    while True:
        try:
            data = tg_api_request("getUpdates", {"offset": offset, "timeout": 25})
            if data.get("ok"):
                for update in data.get("result", []):
                    offset = update["update_id"] + 1

                    callback = update.get("callback_query")
                    if callback:
                        cb_id = callback.get("id")
                        cb_data = callback.get("data")
                        chat_id = ((callback.get("message") or {}).get("chat") or {}).get("id")
                        if cb_id:
                            answer_callback_query(cb_id)
                        if chat_id and cb_data == "show_catalog":
                            send_telegram_message(chat_id, format_catalog_text(), reply_markup=choice_keyboard())
                        continue

                    message = update.get("message") or {}
                    text = (message.get("text") or "").strip()
                    chat_id = (message.get("chat") or {}).get("id")

                    if chat_id and (text == "/start" or text.startswith("/start ")):
                        first_name = (message.get("from") or {}).get("first_name") or "друже"
                        parts = text.split(maxsplit=1)
                        start_arg = parts[1].strip() if len(parts) > 1 else ""

                        if start_arg == "catalog" or start_arg.startswith("item_"):
                            intro = f"Вітаю, {first_name}! Ось наш асортимент <b>{SHOP_NAME}</b>:\n\n"
                            send_telegram_message(
                                chat_id,
                                intro + format_catalog_text(),
                                reply_markup=choice_keyboard(),
                            )
                        else:
                            welcome_text = (
                                f"Вітаю, {first_name}! 📿\n\n"
                                f"Це бот магазину <b>{SHOP_NAME}</b>.\n"
                                f"Оберіть, що вас цікавить: <b>Асортимент</b> чи <b>ТГ-канал</b>:"
                            )
                            send_telegram_message(chat_id, welcome_text, reply_markup=choice_keyboard())
        except Exception as e:
            print(f"Помилка опитування бота: {e}")
            time.sleep(5)


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ shop_name }} — Магазин браслетів ручної роботи</title>
    <meta name="description" content="{{ shop_name }} — авторські браслети з натурального каміння та намистин ручної роботи. Перехід у бота, асортимент та Telegram-канал.">
    <meta name="keywords" content="Dark Book Bracelets, браслети ручної роботи, браслети з каміння, купити браслет">
    <meta property="og:title" content="{{ shop_name }} — Браслети ручної роботи">
    <meta property="og:description" content="Обирайте Асортимент у боті або переходьте у ТГ-канал {{ shop_name }}.">
    <meta property="og:type" content="website">
    <style>
        :root {
            --bg-dark: #0f1012;
            --card-bg: #181a1e;
            --gold: #d4af37;
            --gold-hover: #e8c652;
            --tg-blue: #229ED9;
            --tg-hover: #1c88bc;
            --text-main: #f3f4f6;
            --text-muted: #9ca3af;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }
        body { background-color: var(--bg-dark); color: var(--text-main); line-height: 1.6; }

        header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            padding: 18px 8%;
            background: rgba(15, 16, 18, 0.95);
            border-bottom: 1px solid #262930;
            position: sticky;
            top: 0;
            z-index: 100;
        }
        .logo { font-size: 1.3rem; font-weight: 700; letter-spacing: 1.5px; color: var(--gold); text-transform: uppercase; }
        .nav-actions { display: flex; gap: 10px; flex-wrap: wrap; }
        .nav-btn {
            background: transparent;
            border: 1px solid var(--gold);
            color: var(--gold);
            padding: 8px 16px;
            border-radius: 25px;
            text-decoration: none;
            font-weight: 600;
            font-size: 0.9rem;
            transition: 0.3s;
        }
        .nav-btn:hover { background: var(--gold); color: #000; }
        .nav-btn.tg { border-color: var(--tg-blue); color: #7cccf2; }
        .nav-btn.tg:hover { background: var(--tg-blue); color: #fff; }

        .hero {
            text-align: center;
            padding: 65px 20px 45px;
            max-width: 780px;
            margin: 0 auto;
        }
        .hero h1 { font-size: 2.45rem; margin-bottom: 14px; font-weight: 700; }
        .hero span { color: var(--gold); }
        .hero p { color: var(--text-muted); font-size: 1.08rem; margin-bottom: 28px; }
        .choice-bar {
            display: flex;
            justify-content: center;
            gap: 14px;
            flex-wrap: wrap;
        }
        .btn-gold {
            display: inline-block;
            background: var(--gold);
            color: #000;
            padding: 13px 28px;
            border-radius: 30px;
            font-weight: 700;
            text-decoration: none;
            transition: 0.3s;
        }
        .btn-gold:hover { background: var(--gold-hover); transform: translateY(-2px); }
        .btn-tg {
            display: inline-block;
            background: var(--tg-blue);
            color: #fff;
            padding: 13px 28px;
            border-radius: 30px;
            font-weight: 700;
            text-decoration: none;
            transition: 0.3s;
        }
        .btn-tg:hover { background: var(--tg-hover); transform: translateY(-2px); }

        .catalog {
            max-width: 1200px;
            margin: 20px auto 80px;
            padding: 0 20px;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 28px;
        }
        .card {
            background: var(--card-bg);
            border: 1px solid #262930;
            border-radius: 16px;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            transition: transform 0.3s, border-color 0.3s;
        }
        .card:hover { transform: translateY(-5px); border-color: var(--gold); }

        .img-wrapper {
            width: 100%;
            height: 290px;
            overflow: hidden;
            position: relative;
            background: #121212;
        }
        .img-wrapper img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center 46%;
            transform: scale(1.22);
            transition: transform 0.4s ease;
        }
        .card:hover .img-wrapper img { transform: scale(1.28); }

        .card-body {
            padding: 20px;
            display: flex;
            flex-direction: column;
            flex-grow: 1;
        }
        .card-title { font-size: 1.25rem; font-weight: 600; margin-bottom: 8px; }
        .card-desc { color: var(--text-muted); font-size: 0.92rem; margin-bottom: 16px; flex-grow: 1; }
        
        .size-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 16px;
        }
        .size-row label { font-size: 0.9rem; color: var(--text-muted); }
        .size-row select {
            background: #23262d;
            color: #fff;
            border: 1px solid #353942;
            padding: 6px 10px;
            border-radius: 8px;
            outline: none;
        }

        .card-footer {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            border-top: 1px solid #262930;
            padding-top: 15px;
        }
        .price { font-size: 1.25rem; font-weight: 700; color: var(--gold); }
        .order-btn {
            background: var(--tg-blue);
            color: #fff;
            border: none;
            padding: 10px 16px;
            border-radius: 10px;
            font-weight: 600;
            cursor: pointer;
            font-size: 0.9rem;
            transition: 0.25s;
        }
        .order-btn:hover { background: var(--tg-hover); }

        .modal-overlay {
            display: none;
            position: fixed;
            inset: 0;
            background: rgba(0, 0, 0, 0.78);
            backdrop-filter: blur(4px);
            z-index: 999;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .modal-overlay.active { display: flex; }
        .modal-box {
            background: var(--card-bg);
            border: 1px solid var(--gold);
            border-radius: 18px;
            padding: 28px;
            max-width: 420px;
            width: 100%;
            position: relative;
        }
        .close-modal {
            position: absolute;
            top: 14px;
            right: 18px;
            background: none;
            border: none;
            color: var(--text-muted);
            font-size: 1.5rem;
            cursor: pointer;
        }
        .modal-box h3 { color: var(--gold); margin-bottom: 6px; font-size: 1.35rem; }
        .modal-summary {
            background: #23262d;
            padding: 10px 14px;
            border-radius: 10px;
            font-size: 0.92rem;
            margin: 14px 0 18px;
            color: #e5e7eb;
        }
        .form-group { margin-bottom: 14px; }
        .form-group label { display: block; font-size: 0.88rem; color: var(--text-muted); margin-bottom: 5px; }
        .form-group input {
            width: 100%;
            padding: 11px 12px;
            border-radius: 10px;
            border: 1px solid #353942;
            background: #121417;
            color: #fff;
            font-size: 0.95rem;
            outline: none;
        }
        .form-group input:focus { border-color: var(--gold); }
        .submit-order-btn {
            width: 100%;
            background: var(--gold);
            color: #000;
            border: none;
            padding: 13px;
            border-radius: 10px;
            font-weight: 700;
            font-size: 1rem;
            cursor: pointer;
            margin-top: 6px;
            transition: 0.25s;
        }
        .submit-order-btn:hover { background: var(--gold-hover); }
        .submit-order-btn:disabled { opacity: 0.6; cursor: not-allowed; }

        .success-state { display: none; text-align: center; padding: 10px 0; }
        .success-state h4 { color: #4ade80; font-size: 1.25rem; margin-bottom: 10px; }
        .success-state p { color: var(--text-muted); font-size: 0.95rem; margin-bottom: 18px; }
        .success-choices { display: flex; flex-direction: column; gap: 10px; }

        footer {
            text-align: center;
            padding: 30px 20px;
            border-top: 1px solid #262930;
            color: var(--text-muted);
            font-size: 0.9rem;
        }
        footer a { color: var(--gold); text-decoration: none; }
    </style>
</head>
<body>

<header>
    <div class="logo">{{ shop_name }}</div>
    <div class="nav-actions">
        <a href="{{ bot_catalog_url }}" target="_blank" class="nav-btn">Асортимент у боті</a>
        <a href="{{ tg_url }}" target="_blank" class="nav-btn tg">ТГ-канал</a>
    </div>
</header>

<section class="hero">
    <h1><span>{{ shop_name }}</span> — браслети ручної роботи</h1>
    <p>Оберіть, куди перейти: переглянути <b>Асортимент</b> у нашому Telegram-боті або відкрити <b>ТГ-канал</b>.</p>
    <div class="choice-bar">
        <a href="{{ bot_catalog_url }}" target="_blank" class="btn-gold">Асортимент (бот)</a>
        <a href="{{ tg_url }}" target="_blank" class="btn-tg">ТГ-канал</a>
    </div>
</section>

<main class="catalog">
    {% for item in products %}
    <div class="card">
        <div class="img-wrapper">
            <img src="{{ url_for('static', filename=item.image) }}" alt="{{ item.name }}">
        </div>
        <div class="card-body">
            <h2 class="card-title">{{ item.name }}</h2>
            <p class="card-desc">{{ item.description }}</p>
            
            <div class="size-row">
                <label for="size-{{ item.id }}">Розмір зап'ястя:</label>
                <select id="size-{{ item.id }}">
                    <option value="15 см">15 см</option>
                    <option value="16 см">16 см</option>
                    <option value="17 см" selected>17 см</option>
                    <option value="18 см">18 см</option>
                    <option value="19 см">19 см</option>
                    <option value="20 см">20 см</option>
                </select>
            </div>

            <div class="card-footer">
                <span class="price">{{ item.price }} грн</span>
                <button class="order-btn" onclick="openOrderModal('{{ item.name }}', {{ item.price }}, 'size-{{ item.id }}')">
                    Замовити
                </button>
            </div>
        </div>
    </div>
    {% endfor %}
</main>

<div class="modal-overlay" id="orderModal">
    <div class="modal-box">
        <button class="close-modal" onclick="closeOrderModal()">&times;</button>
        
        <div id="formContainer">
            <h3>Оформлення замовлення</h3>
            <div class="modal-summary" id="modalSummary"></div>
            <form id="orderForm" onsubmit="submitOrder(event)">
                <div class="form-group">
                    <label for="customerName">Ваше ім'я *</label>
                    <input type="text" id="customerName" placeholder="Наприклад: Олена" required>
                </div>
                <div class="form-group">
                    <label for="customerContact">Ваш @username в Telegram або телефон *</label>
                    <input type="text" id="customerContact" placeholder="@username або +380..." required>
                </div>
                <button type="submit" class="submit-order-btn" id="submitBtn">Підтвердити замовлення</button>
            </form>
        </div>

        <div class="success-state" id="successContainer">
            <h4>Замовлення прийнято!</h4>
            <p>Заявку надіслано. Оберіть, куди перейти далі:</p>
            <div class="success-choices">
                <a href="{{ bot_catalog_url }}" target="_blank" class="btn-gold" style="text-align: center;">Асортимент у боті</a>
                <a href="{{ tg_url }}" target="_blank" class="btn-tg" style="text-align: center;">ТГ-канал</a>
            </div>
        </div>
    </div>
</div>

<footer>
    <p>© 2026 {{ shop_name }} — <a href="{{ bot_catalog_url }}" target="_blank">Асортимент у боті</a> · <a href="{{ tg_url }}" target="_blank">ТГ-канал</a>.</p>
</footer>

<script>
    let currentOrder = {};

    function openOrderModal(name, price, selectId) {
        const size = document.getElementById(selectId).value;
        currentOrder = { name, price, size };

        document.getElementById("modalSummary").innerHTML = 
            `<strong>Браслет:</strong> ${name}<br><strong>Розмір:</strong> ${size} &bull; <strong>Сума:</strong> ${price} грн`;
        
        document.getElementById("formContainer").style.display = "block";
        document.getElementById("successContainer").style.display = "none";
        document.getElementById("orderModal").classList.add("active");
    }

    function closeOrderModal() {
        document.getElementById("orderModal").classList.remove("active");
    }

    async funct
        async function submitOrder(event) {
        event.preventDefault();
        const btn = document.getElementById("submitBtn");
        btn.disabled = true;
        btn.textContent = "Надсилаємо...";

        const payload = {
            ...currentOrder,
            customer_name: document.getElementById("customerName").value.trim(),
            customer_contact: document.getElementById("customerContact").value.trim()
        };

        try {
            const response = await fetch("/api/order", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (response.ok) {
                document.getElementById("formContainer").style.display = "none";
                document.getElementById("successContainer").style.display = "block";
                document.getElementById("orderForm").reset();
            } else {
                alert("Не вдалося надіслати заявку. Оберіть Асортимент у боті або ТГ-канал.");
            }
        } catch (err) {
            alert("Помилка з'єднання. Перевірте інтернет.");
        } finally {
            btn.disabled = false;
            btn.textContent = "Підтвердити замовлення";
        }
    }
</script>

</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(
        HTML_TEMPLATE,
        shop_name=SHOP_NAME,
        products=PRODUCTS,
        tg_url=TELEGRAM_CHANNEL_URL,
        bot_url=get_bot_link(),
        bot_catalog_url=get_bot_link("catalog"),
    )


@app.route("/robots.txt")
def robots_txt():
    return "User-agent: *\nAllow: /\n", 200, {"Content-Type": "text/plain"}


@app.route("/api/order", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    product_name = data.get("name", "Не вказано")
    size = data.get("size", "Не вказано")
    price = data.get("price", 0)
    customer_name = data.get("customer_name", "Анонім")
    customer_contact = data.get("customer_contact", "Не вказано")

    message = (
        f"🛍 <b>Нове замовлення ({SHOP_NAME})!</b>\n\n"
        f"📿 <b>Модель:</b> {product_name}\n"
        f"📏 <b>Розмір:</b> {size}\n"
        f"💰 <b>Ціна:</b> {price} грн\n"
        f"👤 <b>Клієнт:</b> {customer_name}\n"
        f"📞 <b>Контакт:</b> {customer_contact}"
    )

    sent = send_telegram_message(ADMIN_CHAT_ID, message)
    if sent:
        return jsonify({"status": "ok"}), 200
    return jsonify({"status": "error"}), 500


threading.Thread(target=poll_bot_updates, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
  
