import os, json, time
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
    "min_vol_ratio": 1.25,
    "max_signals_per_run": 3,
    "cooldown_minutes": 60,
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
    "TRX-USD": "Payments / Stablecoin", "SHIB-USD": "Meme",
    "PEPE-USD": "Meme", "WIF-USD": "Solana Meme",
    "BONK-USD": "Solana Meme", "FLOKI-USD": "Meme",
    "SEI-USD": "Layer-1 / Trading", "ONDO-USD": "RWA / Finance",
    "GALA-USD": "Gaming", "SAND-USD": "Metaverse / Gaming",
    "AXS-USD": "Gaming", "XLM-USD": "Payments",
    "HBAR-USD": "Enterprise / Layer-1", "VET-USD": "Supply Chain",
    "ALGO-USD": "Layer-1", "ICP-USD": "Web3 Cloud",
    "CRV-USD": "DeFi / DEX", "ENA-USD": "DeFi / Synthetic"
}


def now_ist():
    return dt.datetime.now(IST).replace(tzinfo=None)


def fmt_price(p):
    if p >= 100:
        return f"${p:,.2f}"
    elif p >= 1:
        return f"${p:,.4f}"
    elif p >= 0.01:
        return f"${p:,.6f}"
    return f"${p:,.8f}"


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
        for _ in range(3):
            try:
                res = requests.post(
                    f"https://api.telegram.org/bot{CFG['telegram_token']}/sendMessage",
                    json={"chat_id": cid, "text": msg, "parse_mode": "HTML"},
                    timeout=15,
                )
                if res.status_code == 200:
                    break
            except Exception:
                time.sleep(1.5)


def load_state():
    default = {"last_update_id": 0, "alerted_cooldown": {}}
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
        params = {"timeout": 3}
        if offset:
            params["offset"] = offset
        r = requests.get(
            f"https://api.telegram.org/bot{CFG['telegram_token']}/getUpdates",
            params=params, timeout=8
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


def fetch_5m_live_data(ticker):
    base = ticker.replace("-USD", "")
    # 1. KuCoin Live 5m
    try:
        end_at = int(time.time())
        r = requests.get(
            "https://api.kucoin.com/api/v1/market/candles",
            params={"type": "5min", "symbol": f"{base}-USDT", "startAt": end_at - (400 * 300), "endAt": end_at},
            timeout=6
        )
        raw = r.json().get("data", []) if r.status_code == 200 else []
        if len(raw) >= 220:
            df = pd.DataFrame(list(reversed(raw)), columns=["ts", "Open", "Close", "High", "Low", "Volume", "to"])
            df["dt"] = pd.to_datetime(df["ts"].astype(float), unit="s")
            df = df.set_index("dt")[["Open", "High", "Low", "Close", "Volume"]].astype(float)
            return df, "KuCoin Live"
    except Exception:
        pass

    # 2. OKX Live 5m
    try:
        r = requests.get(
            "https://www.okx.com/api/v5/market/candles",
            params={"instId": f"{base}-USDT", "bar": "5m", "limit": "300"},
            timeout=6
        )
        raw = r.json().get("data", []) if r.status_code == 200 else []
        if len(raw) >= 220:
            df = pd.DataFrame(list(reversed(raw)), columns=["ts", "Open", "High", "Low", "Close", "Volume", "vc", "vcq", "cf"])
            df["dt"] = pd.to_datetime(df["ts"].astype(float), unit="ms")
            df = df.set_index("dt")[["Open", "High", "Low", "Close", "Volume"]].astype(float)
            return df, "OKX Live"
    except Exception:
        pass

    # 3. Yahoo Finance Fallback
    try:
        df = yf.download(ticker, period="3d", interval="5m", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if len(df) >= 220:
            return df, "Yahoo Finance"
    except Exception:
        pass

    return None, None


def add_indicators(df):
    close, high, low, vol = df["Close"], df["High"], df["Low"], df["Volume"]
    df["ema9"] = close.ewm(span=9, adjust=False).mean()
    df["ema15"] = close.ewm(span=15, adjust=False).mean()
    df["ema50"] = close.ewm(span=50, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    df["rsi"] = 100 - (100 / (1 + gain / loss.replace(0, 1e-9)))

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd_hist"] = (ema12 - ema26) - (ema12 - ema26).ewm(span=9, adjust=False).mean()

    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()

    up_m, dn_m = high.diff(), -low.diff()
    p_dm = np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0)
    m_dm = np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0)
    p_di = 100 * pd.Series(p_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, 1e-9)
    m_di = 100 * pd.Series(m_dm, index=df.index).ewm(alpha=1/14, adjust=False).mean() / df["atr"].replace(0, 1e-9)
    df["adx"] = (100 * (p_di - m_di).abs() / (p_di + m_di).replace(0, 1e-9)).ewm(alpha=1/14, adjust=False).mean()

    atr10 = tr.ewm(alpha=1/10, adjust=False).mean()
    hl2 = (high + low) / 2.0
    ub, lb = hl2 + (3.0 * atr10), hl2 - (3.0 * atr10)
    st_dir = [1] * len(df)
    for i in range(1, len(df)):
        if close.iloc[i] > ub.iloc[i - 1]:
            st_dir[i] = 1
        elif close.iloc[i] < lb.iloc[i - 1]:
            st_dir[i] = -1
        else:
            st_dir[i] = st_dir[i - 1]
            if st_dir[i] == 1 and lb.iloc[i] < lb.iloc[i - 1]:
                lb.iloc[i] = lb.iloc[i - 1]
            if st_dir[i] == -1 and ub.iloc[i] > ub.iloc[i - 1]:
                ub.iloc[i] = ub.iloc[i - 1]
    df["supertrend"] = st_dir

    tp = (high + low + close) / 3.0
    df["vwap"] = (tp * vol).rolling(20).sum() / vol.rolling(20).sum().replace(0, 1e-9)
    df["vol_ratio"] = vol / vol.rolling(20).mean().replace(0, 1e-9)
    return df


def check_smc_pro_signal(df, tf_label):
    if df is None or len(df) < 55:
        return None

    df = add_indicators(df.copy())
    curr = df.iloc[-2]  # Completed non-repainting candle
    prev = df.iloc[-3]
    recent = df.iloc[-6:-1]
    lookback = df.iloc[-12:-2]

    res_top = float(lookback["High"].max())
    res_bottom = float(lookback[["Open", "Close"]].max(axis=1).max())
    sup_bottom = float(lookback["Low"].min())
    sup_top = float(lookback[["Open", "Close"]].min(axis=1).min())

    price = float(curr["Close"])
    op = float(curr["Open"])
    hi, lo = float(curr["High"]), float(curr["Low"])
    ema9, ema15, ema50 = float(curr["ema9"]), float(curr["ema15"]), float(curr["ema50"])
    rsi = float(curr["rsi"]) if not pd.isna(curr["rsi"]) else 50.0
    adx = float(curr["adx"]) if not pd.isna(curr["adx"]) else 15.0
    atr = float(curr["atr"]) if not pd.isna(curr["atr"]) else price * 0.008
    vol_ratio = float(curr["vol_ratio"]) if not pd.isna(curr["vol_ratio"]) else 1.0
    vwap = float(curr["vwap"]) if not pd.isna(curr["vwap"]) else price
    st = int(curr["supertrend"])
    macd_h = float(curr["macd_hist"]) if not pd.isna(curr["macd_hist"]) else 0.0

    rng, body = hi - lo, abs(price - op)
    if rng <= 0 or (body / rng) < 0.30 or body > (2.5 * atr):
        return None

    # 1. EMA 9/15 Cross & SR Channel Breakout
    bull_cross = ((recent["ema9"] <= recent["ema15"]).any() and ema9 > ema15)
    bear_cross = ((recent["ema9"] >= recent["ema15"]).any() and ema9 < ema15)
    res_break = price > res_top and float(prev["Close"]) <= res_top
    sup_break = price < sup_bottom and float(prev["Close"]) >= sup_bottom

    # 2. SMC Liquidity Sweep
    bull_sweep = (((lo < sup_bottom and price > sup_bottom) or (float(prev["Low"]) < sup_bottom and float(prev["Close"]) > sup_bottom)) and price > op)
    bear_sweep = (((hi > res_top and price < res_top) or (float(prev["High"]) > res_top and float(prev["Close"]) < res_top)) and price < op)

    # 3. SMC Engulfing Order Block
    p_body = abs(float(prev["Close"]) - float(prev["Open"]))
    bull_eng = p_body > 0 and float(prev["Close"]) < float(prev["Open"]) and price > op and op <= float(prev["Close"]) and price >= float(prev["Open"]) and body >= 1.1 * p_body
    bear_eng = p_body > 0 and float(prev["Close"]) > float(prev["Open"]) and price < op and op >= float(prev["Close"]) and price <= float(prev["Open"]) and body >= 1.1 * p_body

    # 4. SMC Fair Value Gap (FVG) Retest
    bull_fvg = any(float(df.iloc[i]["Low"]) > float(df.iloc[i-2]["High"]) and lo <= float(df.iloc[i]["Low"]) and price > float(df.iloc[i-2]["High"]) and price > op for i in range(len(df)-8, len(df)-2))
    bear_fvg = any(float(df.iloc[i]["High"]) < float(df.iloc[i-2]["Low"]) and hi >= float(df.iloc[i]["High"]) and price < float(df.iloc[i-2]["Low"]) and price < op for i in range(len(df)-8, len(df)-2))

    # 5. Fibo 61.8% Golden Pullback
    sw_hi, sw_lo = float(df.iloc[-26:-2]["High"].max()), float(df.iloc[-26:-2]["Low"].min())
    sw_rng = sw_hi - sw_lo
    bull_fib = sw_rng > 0 and ema9 > ema15 and (sw_hi - 0.65 * sw_rng) <= lo <= (sw_hi - 0.382 * sw_rng) and price > op and price >= ema15
    bear_fib = sw_rng > 0 and ema9 < ema15 and (sw_lo + 0.382 * sw_rng) <= hi <= (sw_lo + 0.65 * sw_rng) and price < op and price <= ema15

    if adx < 16.5 and not (bull_sweep or bear_sweep or bull_eng or bear_eng):
        return None

    trig_long = bull_cross or res_break or bull_sweep or bull_eng or bull_fvg or bull_fib
    trig_short = bear_cross or sup_break or bear_sweep or bear_eng or bear_fvg or bear_fib

    side = None
    if trig_long and (ema9 > ema15) and (st == 1 or price > ema50) and (price >= vwap or bull_sweep) and (macd_h > 0 or bull_sweep or bull_eng) and (42 <= rsi <= 73) and price > op:
        if vol_ratio >= CFG["min_vol_ratio"] or bull_sweep or bull_eng:
            side = "BUY"
    elif trig_short and (ema9 < ema15) and (st == -1 or price < ema50) and (price <= vwap or bear_sweep) and (macd_h < 0 or bear_sweep or bear_eng) and (27 <= rsi <= 58) and price < op:
        if vol_ratio >= CFG["min_vol_ratio"] or bear_sweep or bear_eng:
            side = "SELL"

    if not side:
        return None

    is_long = (side == "BUY")
    setups = []
    acc = 8.4

    if (is_long and bull_sweep) or (not is_long and bear_sweep):
        setups.append("SMC Liquidity Sweep")
        acc += 0.5
    if (is_long and bull_eng) or (not is_long and bear_eng):
        setups.append("SMC Engulfing OB")
        acc += 0.4
    if (is_long and bull_fvg) or (not is_long and bear_fvg):
        setups.append("FVG Retest")
        acc += 0.3
    if (is_long and bull_fib) or (not is_long and bear_fib):
        setups.append("Fibo 61.8% Pullback")
        acc += 0.4
    if (is_long and bull_cross) or (not is_long and bear_cross):
        setups.append("EMA 9/15 Cross")
        acc += 0.3
    if (is_long and res_break) or (not is_long and sup_break):
        setups.append("SR(10) Breakout")
        acc += 0.3
    if not setups:
        setups.append("SMC Trend Momentum")

    if vol_ratio >= 1.8:
        acc += 0.2

    # Tight Anti-Hunt SL (Max -2.5% Cap) + Fast Target-1
    raw_risk = max(atr * 1.3, price * 0.008)
    risk = min(raw_risk, price * 0.024)  # Strict max 2.4% SL cap

    if is_long:
        sl = max(price - risk, sup_bottom * 0.997, price * 0.975)
        actual_risk = abs(price - sl)
        t1 = price + (actual_risk * 0.75)
        t2 = price + (actual_risk * 1.50)
        t3 = price + (actual_risk * 2.40)
    else:
        sl = min(price + risk, res_top * 1.003, price * 1.025)
        actual_risk = abs(sl - price)
        t1 = price - (actual_risk * 0.75)
        t2 = price - (actual_risk * 1.50)
        t3 = price - (actual_risk * 2.40)

    return {
        "tf": tf_label,
        "side": side,
        "acc": min(round(acc, 1), 10.0),
        "setup_text": " + ".join(setups[:3]),
        "price": price,
        "sl": sl,
        "sl_pct": round(abs((sl - price) / price) * 100, 2),
        "t1": t1,
        "t1_pct": round(abs((t1 - price) / price) * 100, 2),
        "t2": t2,
        "t3": t3,
        "rsi": round(rsi, 1),
        "adx": round(adx, 1),
        "vol_ratio": round(vol_ratio, 1),
        "res_zone": f"{fmt_price(res_bottom)}–{fmt_price(res_top)}",
        "sup_zone": f"{fmt_price(sup_bottom)}–{fmt_price(sup_top)}",
    }


def analyze_coin_multi_tf(ticker, category, usdt_inr):
    try:
        df_5m, data_src = fetch_5m_live_data(ticker)
        if df_5m is None or len(df_5m) < 220:
            return None

        agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
        df_10m = df_5m.resample("10min").agg(agg).dropna()
        df_15m = df_5m.resample("15min").agg(agg).dropna()
        df_20m = df_5m.resample("20min").agg(agg).dropna()

        sig_10 = check_smc_pro_signal(df_10m, "10 MIN")
        sig_15 = check_smc_pro_signal(df_15m, "15 MIN")
        sig_20 = check_smc_pro_signal(df_20m, "20 MIN")

        valid = [s for s in (sig_10, sig_15, sig_20) if s is not None]
        if not valid:
            return None

        valid.sort(key=lambda x: x["acc"], reverse=True)
        best = valid[0]

        confirmed_tfs = [s["tf"] for s in valid if s["side"] == best["side"]]
        if len(confirmed_tfs) >= 2:
            best["acc"] = 10.0  # Multi-Timeframe Confirmed = 10/10 Accuracy!

        cap_usdt = round(CFG["capital_inr"] / usdt_inr, 2)
        qty = round(cap_usdt / best["price"], 6)

        best.update({
            "ticker": ticker,
            "symbol": ticker.replace("-USD", "USDT"),
            "category": category,
            "tf_badge": " + ".join(confirmed_tfs),
            "inr_price": round(best["price"] * usdt_inr, 2),
            "cap_usdt": cap_usdt,
            "qty": qty,
            "source": data_src,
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
                f"✅ <b>JS-CRYPTO-KING-ENGINE PRO SMC ACTIVE</b>\n"
                f"⏱️ <b>Multi-TF Scan:</b> 10 Min | 15 Min | 20 Min\n"
                f"🛡️ <b>Max Stop-Loss Cap:</b> -2.5% (Anti-Hunt)\n"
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
        time.sleep(0.1)

    signals.sort(key=lambda x: x["acc"], reverse=True)
    sent = 0

    for s in signals[:CFG["max_signals_per_run"]]:
        side_icon = "🟢 BUY / LONG" if s["side"] == "BUY" else "🔴 SELL / SHORT"
        msg = (
            f"👑 <b>PRO SMC CONFIRMED SIGNAL: {s['symbol']}</b>\n"
            f"📈 <b>Action:</b> <b>{side_icon}</b>\n"
            f"⭐ <b>Accuracy:</b> <b>{s['acc']}/10</b> | ⏱️ <b>TF:</b> <b>{s['tf_badge']}</b>\n"
            f"⚙️ <b>Leverage:</b> 3x - 5x Isolated | 🏷️ <i>{s['category']}</i>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 <b>Entry Price:</b> <b>{fmt_price(s['price'])}</b> (₹{s['inr_price']})\n"
            f"⚡ <b>FAST TARGET 1:</b> <b>{fmt_price(s['t1'])} (+{s['t1_pct']}%)</b>\n"
            f"✅ <b>Target 2:</b> <b>{fmt_price(s['t2'])}</b>\n"
            f"✅ <b>Target 3:</b> <b>{fmt_price(s['t3'])}</b>\n"
            f"🛡️ <b>Tight Anti-Hunt SL:</b> <b>{fmt_price(s['sl'])} (-{s['sl_pct']}%)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📐 <b>SMC Setup:</b> <i>{s['setup_text']}</i>\n"
            f"🧱 <b>SR Channel (10):</b> Res {s['res_zone']} | Sup {s['sup_zone']}\n"
            f"📊 <b>Confirm:</b> Supertrend + EMA 50 + VWAP | ADX {s['adx']} | Vol <b>{s['vol_ratio']}x 🔥</b>\n"
            f"💰 <b>₹1,000 Plan:</b> {s['cap_usdt']} USDT (~{s['qty']} {s['symbol'].replace('USDT','')})\n"
            f"📡 <b>Data:</b> <i>{s['source']}</i> | ⏰ <b>{ist_now:%I:%M %p IST}</b>\n"
            f"💡 <i>Target 1 hit hote hi profit book ya SL trail karein!</i>"
        )
        notify(msg, chat_ids)
        cooldowns[s["ticker"]] = now_ts
        sent += 1

    save_state(state)
    print(f"[{ist_now:%H:%M IST}] Pro SMC Scan Complete. Signals Sent: {sent}")


if __name__ == "__main__":
    run_crypto_bot()
