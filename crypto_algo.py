import os
import json
import datetime as dt
import numpy as np
import pandas as pd
import yfinance as yf
import requests

CFG = {
    "telegram_token": os.getenv("TELEGRAM_TOKEN", "8931332082:AAGJjIdXlwqDQTudK8sMEqlyYhZOjCstsy0").strip(),
    "default_chat_id": os.getenv("DEFAULT_CHAT_ID", "8614440597").strip(),
    "state_file": "js_crypto_atoz_state.json",
    "fallback_usdt_inr": 86.5,
    "capital_inr": 1000.0,
    "min_vol_ratio": 1.35,
    "whale_vol_ratio": 2.8,
    "max_signals_per_run": 3,
    "cooldown_minutes": 45,
}

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

COINS = {
    "BTC-USD": "Layer-1 / King", "ETH-USD": "Layer-1 / Smart Contract",
    "SOL-USD": "Layer-1 / High Speed", "BNB-USD": "Exchange / Layer-1",
    "XRP-USD": "Payments", "ADA-USD": "Layer-1",
    "DOGE-USD": "Meme / Payments", "AVAX-USD": "Layer-1",
    "LINK-USD": "Oracle / DeFi", "DOT-USD": "Interoperability",
    "SUI-USD": "Layer-1 / Move", "APT-USD": "Layer-1 / Move",
    "NEAR-USD": "AI / Layer-1", "RENDER-USD": "AI / GPU",
    "FET-USD": "AI / Agents", "TAO-USD": "AI / Bittensor",
    "GRT-USD": "AI / Indexing", "FIL-USD": "DePIN / Storage",
    "INJ-USD": "DeFi / Layer-1", "UNI-USD": "DeFi / DEX",
    "AAVE-USD": "DeFi / Lending", "MKR-USD": "DeFi / RWA",
    "RUNE-USD": "DeFi / Cross-Chain", "JUP-USD": "Solana DeFi",
    "ARB-USD": "Layer-2 / ETH", "OP-USD": "Layer-2 / ETH",
    "POL-USD": "Layer-2 / Polygon", "IMX-USD": "Layer-2 / Gaming",
    "STRK-USD": "Layer-2 / ZK", "ATOM-USD": "Cosmos Ecosystem",
    "LTC-USD": "Payments", "BCH-USD": "Payments",
    "TON-USD": "Telegram Ecosystem", "TRX-USD": "Payments / Stablecoin",
    "SHIB-USD": "Meme", "PEPE-USD": "Meme",
    "WIF-USD": "Solana Meme", "BONK-USD": "Solana Meme",
    "FLOKI-USD": "Meme", "SEI-USD": "Layer-1 / Trading",
    "ONDO-USD": "RWA / Finance", "GALA-USD": "Gaming",
    "SAND-USD": "Metaverse / Gaming", "AXS-USD": "Gaming",
    "XLM-USD": "Payments", "HBAR-USD": "Enterprise / Layer-1",
    "VET-USD": "Supply Chain", "ALGO-USD": "Layer-1",
    "ICP-USD": "Web3 Cloud", "XMR-USD": "Privacy"
}


def now_ist():
    return dt.datetime.now(IST).replace(tzinfo=None)


def fmt_price(p):
    if p >= 100:
        return f"${p:,.2f}"
    elif p >= 1:
        return f"${p:,.4f}"
    else:
        return f"${p:,.6f}"


def get_live_usdt_inr():
    try:
        df = yf.download("INR=X", period="2d", interval="1h", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if not df.empty:
            return round(float(df["Close"].iloc[-1]), 2)
    except Exception:
        pass
    return CFG["fallback_usdt_inr"]


def notify(msg, chat_ids):
    print(f"[{now_ist():%d-%b %I:%M %p}]\n{msg}\n")
    if not CFG["telegram_token"] or not chat_ids:
        return
    for cid in chat_ids:
        try:
            res = requests.post(
                f"https://api.telegram.org/bot{CFG['telegram_token']}/sendMessage",
                json={"chat_id": cid, "text": msg, "parse_mode": "HTML"},
                timeout=15,
            )
            print(f"Telegram send to {cid} -> Status {res.status_code}")
        except Exception as e:
            print("Telegram send error:", e)


def load_state():
    default = {
        "last_update_id": 0,
        "alerted_cooldown": {},
    }
    if os.path.exists(CFG["state_file"]):
        try:
            with open(CFG["state_file"]) as f:
                return {**default, **json.load(f)}
        except Exception:
            pass
    return default


def save_state(state):
    with open(CFG["state_file"], "w") as f:
        json.dump(state, f, indent=2)


def process_telegram_updates(state):
    ids = {str(CFG["default_chat_id"])} if CFG["default_chat_id"] else set()
    commands = []
    if not CFG["telegram_token"]:
        return list(ids), commands
    try:
        offset = state.get("last_update_id", 0) + 1 if state.get("last_update_id", 0) else None
        params = {"timeout": 5}
        if offset:
            params["offset"] = offset
        r = requests.get(
            f"https://api.telegram.org/bot{CFG['telegram_token']}/getUpdates",
            params=params,
            timeout=10,
        ).json()
        for item in r.get("result", []):
            uid = item.get("update_id", 0)
            if uid > state.get("last_update_id", 0):
                state["last_update_id"] = uid
            msg_obj = item.get("message", {})
            cid = msg_obj.get("chat", {}).get("id")
            text = (msg_obj.get("text") or "").strip().lower()
            if cid:
                ids.add(str(cid))
            if text in ("/start", "/status", "/report"):
                commands.append((str(cid), text))
    except Exception:
        pass
    return list(ids), commands


def add_indicators(df):
    close, high, low, vol = df["Close"], df["High"], df["Low"], df["Volume"]

    df["ema9"] = close.ewm(span=9, adjust=False).mean()
    df["ema15"] = close.ewm(span=15, adjust=False).mean()
    df["ema50"] = close.ewm(span=50, adjust=False).mean()

    # RSI (14)
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    df["rsi"] = 100 - (100 / (1 + gain / loss.replace(0, 1e-9)))

    # MACD (12, 26, 9)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd_hist"] = (ema12 - ema26) - (ema12 - ema26).ewm(span=9, adjust=False).mean()

    # ATR (14)
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs()
    ], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()

    # ADX (14)
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, 1e-9)
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, 1e-9)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, 1e-9)
    df["adx"] = dx.ewm(alpha=1/14, adjust=False).mean()

    # Supertrend (10, 3)
    atr10 = tr.ewm(alpha=1/10, adjust=False).mean()
    hl2 = (high + low) / 2.0
    upper_band = hl2 + (3.0 * atr10)
    lower_band = hl2 - (3.0 * atr10)
    st_dir = [1] * len(df)
    for i in range(1, len(df)):
        if close.iloc[i] > upper_band.iloc[i - 1]:
            st_dir[i] = 1
        elif close.iloc[i] < lower_band.iloc[i - 1]:
            st_dir[i] = -1
        else:
            st_dir[i] = st_dir[i - 1]
            if st_dir[i] == 1 and lower_band.iloc[i] < lower_band.iloc[i - 1]:
                lower_band.iloc[i] = lower_band.iloc[i - 1]
            if st_dir[i] == -1 and upper_band.iloc[i] > upper_band.iloc[i - 1]:
                upper_band.iloc[i] = upper_band.iloc[i - 1]
    df["supertrend"] = st_dir

    # Rolling VWAP & Volume Ratio
    tp = (high + low + close) / 3.0
    df["vwap"] = (tp * vol).rolling(20).sum() / vol.rolling(20).sum().replace(0, 1e-9)
    df["vol_ratio"] = vol / vol.rolling(20).mean().replace(0, 1e-9)
    return df


def check_timeframe_signal(df, tf_label):
    """
    10m, 15m, ya 20m timeframe par EMA 9/15 + SR Channel (10) + Supertrend + MACD check karta hai.
    """
    if df is None or len(df) < 55:
        return None

    df = add_indicators(df.copy())
    # Completed candle (iloc[-2]) use karte hain taaki live candle repaint na ho
    curr = df.iloc[-2]
    prev = df.iloc[-3]
    recent = df.iloc[-5:-1]

    lookback = df.iloc[-12:-2]
    res_top = float(lookback["High"].max())
    res_bottom = float(lookback[["Open", "Close"]].max(axis=1).max())
    sup_bottom = float(lookback["Low"].min())
    sup_top = float(lookback[["Open", "Close"]].min(axis=1).min())

    price = float(curr["Close"])
    ema9, ema15, ema50 = float(curr["ema9"]), float(curr["ema15"]), float(curr["ema50"])
    rsi = float(curr["rsi"]) if not pd.isna(curr["rsi"]) else 50.0
    adx = float(curr["adx"]) if not pd.isna(curr["adx"]) else 15.0
    atr = float(curr["atr"]) if not pd.isna(curr["atr"]) else price * 0.01
    vol_ratio = float(curr["vol_ratio"]) if not pd.isna(curr["vol_ratio"]) else 1.0
    vwap = float(curr["vwap"]) if not pd.isna(curr["vwap"]) else price
    st = int(curr["supertrend"])
    macd_h = float(curr["macd_hist"]) if not pd.isna(curr["macd_hist"]) else 0.0

    if adx < 19.0:
        return None

    bull_cross = ((recent["ema9"] <= recent["ema15"]).any() and ema9 > ema15) or (float(prev["ema9"]) <= float(prev["ema15"]) and ema9 > ema15)
    bear_cross = ((recent["ema9"] >= recent["ema15"]).any() and ema9 < ema15) or (float(prev["ema9"]) >= float(prev["ema15"]) and ema9 < ema15)
    res_break = price > res_top
    sup_break = price < sup_bottom

    side = None
    reason = ""
    score = 0

    # CONFIRMED BUY: EMA 9 > EMA 15 + (Cross ya SR Breakout) + Supertrend UP + VWAP + MACD + Trend
    if (ema9 > ema15) and (bull_cross or res_break) and (price > ema50) and (price > vwap) and (st == 1) and (macd_h > 0):
        if 48 <= rsi <= 74 and vol_ratio >= CFG["min_vol_ratio"]:
            side = "BUY"
            reason = "SR RESISTANCE BREAKOUT + EMA 9/15 🚀" if res_break else "EMA 9/15 BULLISH CROSS + SUPERTREND ⚡"
            score = int(min(100, 75 + (adx - 18) + (vol_ratio * 4)))

    # CONFIRMED SELL: EMA 9 < EMA 15 + (Cross ya SR Breakdown) + Supertrend DOWN + VWAP + MACD + Trend
    elif (ema9 < ema15) and (bear_cross or sup_break) and (price < ema50) and (price < vwap) and (st == -1) and (macd_h < 0):
        if 26 <= rsi <= 52 and vol_ratio >= CFG["min_vol_ratio"]:
            side = "SELL"
            reason = "SR SUPPORT BREAKDOWN + EMA 9/15 📉" if sup_break else "EMA 9/15 BEARISH CROSS + SUPERTREND ⚡"
            score = int(min(100, 75 + (adx - 18) + (vol_ratio * 4)))

    if not side:
        return None

    # Anti-Hunt SL & Targets
    swing_low = float(df["Low"].iloc[-16:-1].min())
    swing_high = float(df["High"].iloc[-16:-1].max())
    if side == "BUY":
        sl = min(price - (1.8 * atr), swing_low * 0.994)
        sl = max(price * 0.955, min(price * 0.985, sl))
        risk = abs(price - sl)
        t1, t2, t3 = price + (1.6 * risk), price + (2.8 * risk), price + (4.2 * risk)
    else:
        sl = max(price + (1.8 * atr), swing_high * 1.006)
        sl = min(price * 1.045, max(price * 1.015, sl))
        risk = abs(price - sl)
        t1, t2, t3 = price - (1.6 * risk), price - (2.8 * risk), price - (4.2 * risk)

    return {
        "tf": tf_label,
        "side": side,
        "score": score,
        "reason": reason,
        "price": price,
        "sl": sl,
        "t1": t1,
        "t2": t2,
        "t3": t3,
        "rsi": round(rsi, 1),
        "adx": round(adx, 1),
        "vol_ratio": round(vol_ratio, 1),
        "res_zone": f"{fmt_price(res_bottom)}–{fmt_price(res_top)}",
        "sup_zone": f"{fmt_price(sup_bottom)}–{fmt_price(sup_top)}",
    }


def analyze_coin_multi_tf(ticker, category, usdt_inr):
    """
    5m data fetch karke usse exact 10m, 15m, aur 20m candles banata hai aur teeno par scan karta hai.
    """
    try:
        df_5m = yf.download(ticker, period="5d", interval="5m", progress=False)
        if isinstance(df_5m.columns, pd.MultiIndex):
            df_5m.columns = df_5m.columns.get_level_values(0)
        df_5m = df_5m[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if len(df_5m) < 250:
            return None

        agg_rules = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
        df_10m = df_5m.resample("10min").agg(agg_rules).dropna()
        df_15m = df_5m.resample("15min").agg(agg_rules).dropna()
        df_20m = df_5m.resample("20min").agg(agg_rules).dropna()

        sig_10 = check_timeframe_signal(df_10m, "10 MIN")
        sig_15 = check_timeframe_signal(df_15m, "15 MIN")
        sig_20 = check_timeframe_signal(df_20m, "20 MIN")

        valid_sigs = [s for s in (sig_10, sig_15, sig_20) if s is not None]
        if not valid_sigs:
            return None

        # Best timeframe pick karein (20m > 15m > 10m priority + highest score)
        valid_sigs.sort(key=lambda x: x["score"], reverse=True)
        best = valid_sigs[0]

        confirmed_tfs = [s["tf"] for s in valid_sigs if s["side"] == best["side"]]
        tf_badge = " + ".join(confirmed_tfs)
        if len(confirmed_tfs) >= 2:
            best["score"] = min(100, best["score"] + 10)

        cap_usdt = round(CFG["capital_inr"] / usdt_inr, 2)
        qty = round(cap_usdt / best["price"], 6)

        best.update({
            "ticker": ticker,
            "symbol": ticker.replace("-USD", "/USDT"),
            "category": category,
            "tf_badge": tf_badge,
            "inr_price": round(best["price"] * usdt_inr, 2),
            "cap_usdt": cap_usdt,
            "qty": qty,
        })
        return best
    except Exception:
        return None


def run_crypto_bot():
    ist_now = now_ist()
    now_ts = dt.datetime.now(dt.timezone.utc).timestamp()
    state = load_state()
    chat_ids, commands = process_telegram_updates(state)

    usdt_inr = get_live_usdt_inr()

    for cid, cmd in commands:
        if cmd in ("/start", "/status", "/report"):
            notify(
                f"✅ <b>JS CRYPTO CONFIRMED SIGNAL BOT ACTIVE</b>\n"
                f"⏱️ <b>Active Timeframes:</b> 10 Min | 15 Min | 20 Min\n"
                f"📰 <b>News Alerts:</b> OFF (Sirf Confirmed BUY/SELL Signals)\n"
                f"💱 <b>Live USDT/INR:</b> ₹{usdt_inr}\n"
                f"⏰ <b>Scan Time:</b> {ist_now:%d-%b %I:%M %p IST}",
                [cid],
            )

    cooldowns = state.setdefault("alerted_cooldown", {})
    cd_secs = CFG["cooldown_minutes"] * 60
    signals = []

    for ticker, category in COINS.items():
        if (now_ts - cooldowns.get(ticker, 0)) < cd_secs:
            continue
        sig = analyze_coin_multi_tf(ticker, category, usdt_inr)
        if sig:
            signals.append(sig)

    signals.sort(key=lambda x: x["score"], reverse=True)
    sent = 0

    for s in signals[:CFG["max_signals_per_run"]]:
        side_icon = "LONG / BUY 🟢" if s["side"] == "BUY" else "SHORT / SELL 🔴"
        msg = (
            f"🚨 <b>CONFIRMED CRYPTO SIGNAL: {s['symbol']} ({side_icon})</b>\n"
            f"⏱️ <b>Confirmed Timing:</b> <b>{s['tf_badge']}</b>\n"
            f"⭐ <b>Signal Score:</b> {s['score']}/100 | <b>Sector:</b> {s['category']}\n"
            f"⚡ <b>Trigger:</b> {s['reason']}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 <b>Entry Price:</b> <b>{fmt_price(s['price'])}</b> (₹{s['inr_price']})\n"
            f"🛡️ <b>Anti-Hunt SL:</b> <b>{fmt_price(s['sl'])}</b>\n"
            f"✅ <b>Target 1:</b> <b>{fmt_price(s['t1'])}</b>\n"
            f"✅ <b>Target 2:</b> <b>{fmt_price(s['t2'])}</b>\n"
            f"✅ <b>Target 3:</b> <b>{fmt_price(s['t3'])}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🧱 <b>SR Channel (10):</b> Res {s['res_zone']} | Sup {s['sup_zone']}\n"
            f"📊 <b>Indicators:</b> ADX {s['adx']} | RSI {s['rsi']} | Vol <b>{s['vol_ratio']}x 🔥</b>\n"
            f"💰 <b>₹1,000 Trade Plan:</b> {s['cap_usdt']} USDT (~{s['qty']} {s['symbol'].split('/')[0]})\n"
            f"⏰ <b>Scan Time:</b> {ist_now:%d-%b %I:%M %p IST}"
        )
        notify(msg, chat_ids)
        cooldowns[s["ticker"]] = now_ts
        sent += 1

    save_state(state)
    print(f"[{ist_now:%H:%M IST}] Crypto Scan Complete. Confirmed Signals Sent: {sent}")


if __name__ == "__main__":
    run_crypto_bot()
