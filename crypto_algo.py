import os
import json
import datetime as dt
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import yfinance as yf
import requests

CFG = {
    "telegram_token": "8931332082:AAGJjIdXlwqDQTudK8sMEqlyYhZOjCstsy0",
    "default_chat_id": "8614440597",
    "state_file": "js_crypto_atoz_state.json",
    "fallback_usdt_inr": 86.5,
    "capital_inr": 1000.0,
    "risk_per_trade_pct": 0.03,
    "min_vol_ratio": 1.6,
    "whale_vol_ratio": 3.0,
    "max_active_trades": 5,
    "cooldown_hours": 6,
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

CRYPTO_INDICES = {
    "BTC-USD": "BITCOIN (BTC)",
    "ETH-USD": "ETHEREUM (ETH)",
    "SOL-USD": "SOLANA (SOL)",
    "BNB-USD": "BINANCE (BNB)",
    "XRP-USD": "RIPPLE (XRP)",
    "DOGE-USD": "DOGECOIN (DOGE)",
    "ADA-USD": "CARDANO (ADA)"
}

NEWS_KEYWORDS = [
    "sec", "etf", "fed", "rate", "hack", "ban", "binance", "blackrock",
    "bitcoin", "ethereum", "solana", "surge", "crash", "rally", "dump",
    "whale", "approval", "regulation", "trump", "powell", "record", "all-time"
]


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


def get_global_macro_metrics():
    mcap_str, vol_str, btc_dom, eth_dom, usdt_dom, fng_str = "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"
    try:
        g = requests.get("https://api.coingecko.com/api/v3/global", timeout=10).json().get("data", {})
        total_mcap = g.get("total_market_cap", {}).get("usd", 0)
        total_vol = g.get("total_volume", {}).get("usd", 0)
        mcap_chg = g.get("market_cap_change_percentage_24h_usd", 0)
        dom = g.get("market_cap_percentage", {})
        if total_mcap:
            mcap_str = f"${total_mcap/1e12:.2f}T ({mcap_chg:+.2f}%)"
        if total_vol:
            vol_str = f"${total_vol/1e9:.1f}B"
        if dom.get("btc"):
            btc_dom = f"{dom['btc']:.1f}%"
        if dom.get("eth"):
            eth_dom = f"{dom['eth']:.1f}%"
        if dom.get("usdt"):
            usdt_dom = f"{dom['usdt']:.1f}%"
    except Exception:
        pass

    try:
        fg = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10).json().get("data", [{}])[0]
        if fg.get("value"):
            fng_str = f"{fg['value']}/100 ({fg.get('value_classification', '')})"
    except Exception:
        pass

    return mcap_str, vol_str, btc_dom, eth_dom, usdt_dom, fng_str


def notify(msg, chat_ids):
    print(f"[{now_ist():%d-%b %I:%M %p}]\n{msg}\n")
    if not CFG["telegram_token"] or not chat_ids:
        return
    for cid in chat_ids:
        try:
            res = requests.post(
                f"https://api.telegram.org/bot{CFG['telegram_token']}/sendMessage",
                data={"chat_id": cid, "text": msg},
                timeout=15,
            )
            print(f"Telegram send to {cid} -> Status {res.status_code}")
        except Exception as e:
            print("Telegram send error:", e)


def load_state():
    default = {
        "init": False,
        "morning_date": "",
        "night_date": "",
        "last_update_id": 0,
        "seen_news": [],
        "alerted_cooldown": {},
        "active_trades": {}
    }
    if os.path.exists(CFG["state_file"]):
        try:
            with open(CFG["state_file"]) as f:
                return {**default, **json.load(f)}
        except Exception:
            pass
    return default


def save_state(state):
    state["seen_news"] = state["seen_news"][-60:]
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
        r = requests.get(f"https://api.telegram.org/bot{CFG['telegram_token']}/getUpdates", params=params, timeout=10).json()
        for item in r.get("result", []):
            uid = item.get("update_id", 0)
            if uid > state.get("last_update_id", 0):
                state["last_update_id"] = uid
            msg_obj = item.get("message", {})
            cid = msg_obj.get("chat", {}).get("id")
            text = (msg_obj.get("text") or "").strip().lower()
            if cid:
                ids.add(str(cid))
            if text in ("/start", "/status", "/report", "/positions"):
                commands.append((str(cid), text))
    except Exception:
        pass
    return list(ids), commands


def compute_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, 1e-9)
    return 100 - (100 / (1 + rs))


def compute_adx_atr(df, period=14):
    high, low, close = df["High"], df["Low"], df["Close"]
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1/period, adjust=False).mean() / atr.replace(0, 1e-9)
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1/period, adjust=False).mean() / atr.replace(0, 1e-9)
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, 1e-9))
    adx = dx.ewm(alpha=1/period, adjust=False).mean()
    return float(adx.iloc[-1]), float(atr.iloc[-1])


# ADDED FEATURE 1 & 2: SR Channel (10) + EMA Cross (9, 15) Detector
def get_sr_channel_10_and_ema_cross(df):
    ema9_s = df["Close"].ewm(span=9, adjust=False).mean()
    ema15_s = df["Close"].ewm(span=15, adjust=False).mean()

    ema9_now, ema15_now = float(ema9_s.iloc[-1]), float(ema15_s.iloc[-1])
    ema9_prev, ema15_prev = float(ema9_s.iloc[-2]), float(ema15_s.iloc[-2])

    fresh_bull_cross = (ema9_prev <= ema15_prev) and (ema9_now > ema15_now)
    fresh_bear_cross = (ema9_prev >= ema15_prev) and (ema9_now < ema15_now)

    # SR Channel (10) - Pichhli 10 candles ka Red Resistance & Green Support Zone
    lookback = df.iloc[-11:-1]
    res_top = float(lookback["High"].max())
    res_bottom = float(lookback[["Open", "Close"]].max(axis=1).max())
    sup_bottom = float(lookback["Low"].min())
    sup_top = float(lookback[["Open", "Close"]].min(axis=1).min())

    curr_close = float(df["Close"].iloc[-1])
    res_breakout = curr_close > res_top
    sup_breakdown = curr_close < sup_bottom

    if res_breakout and (ema9_now > ema15_now):
        sr_status = "RESISTANCE BREAKOUT (BUY) 🚀"
    elif sup_breakdown and (ema9_now < ema15_now):
        sr_status = "SUPPORT BREAKDOWN (SELL) 📉"
    elif fresh_bull_cross:
        sr_status = "FRESH EMA 9/15 BULLISH CROSS ⚡"
    elif fresh_bear_cross:
        sr_status = "FRESH EMA 9/15 BEARISH CROSS ⚡"
    else:
        sr_status = "INSIDE SR CHANNEL (10)"

    return {
        "res_top": res_top,
        "res_bottom": res_bottom,
        "sup_top": sup_top,
        "sup_bottom": sup_bottom,
        "res_breakout": res_breakout,
        "sup_breakdown": sup_breakdown,
        "fresh_bull_cross": fresh_bull_cross,
        "fresh_bear_cross": fresh_bear_cross,
        "sr_status": sr_status
    }


def calculate_crypto_anti_hunt_sl(df, curr_price, side, atr):
    high, low = df["High"], df["Low"]
    if pd.isna(atr) or atr <= 0:
        atr = curr_price * 0.015

    swing_low = float(low.iloc[-16:-1].min())
    swing_high = float(high.iloc[-16:-1].max())
    low_24h = float(low.iloc[-25:-1].min())
    high_24h = float(high.iloc[-25:-1].max())

    if side == "BUY":
        cluster_floor = min(swing_low, low_24h)
        raw_sl = min(curr_price - (1.8 * atr), cluster_floor * 0.992)
        sl = max(curr_price * 0.945, min(curr_price * 0.978, raw_sl))
        note = f"Protected below Swing Low {fmt_price(swing_low)} & 24h Low {fmt_price(low_24h)}"
    else:
        cluster_ceil = max(swing_high, high_24h)
        raw_sl = max(curr_price + (1.8 * atr), cluster_ceil * 1.008)
        sl = min(curr_price * 1.055, max(curr_price * 1.022, raw_sl))
        note = f"Protected above Swing High {fmt_price(swing_high)} & 24h High {fmt_price(high_24h)}"

    risk = abs(curr_price - sl)
    t1 = curr_price + (1.8 * risk) if side == "BUY" else curr_price - (1.8 * risk)
    t2 = curr_price + (3.2 * risk) if side == "BUY" else curr_price - (3.2 * risk)
    sl_pct = round((risk / curr_price) * 100, 2)
    return sl, t1, t2, sl_pct, note


def check_breaking_crypto_news(state, chat_ids):
    feeds = [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
        "https://decrypt.co/feed",
        "https://bitcoinmagazine.com/.rss/full/"
    ]
    alerts = []
    for url in feeds:
        try:
            r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:4]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                if not title or title in state["seen_news"]:
                    continue
                state["seen_news"].append(title)
                if any(k in title.lower() for k in NEWS_KEYWORDS):
                    alerts.append(f"• {title}\n  🔗 {link}")
        except Exception:
            pass

    if alerts:
        notify("📰 BREAKING CRYPTO MARKET NEWS\n━━━━━━━━━━━━━━━━━━━━━━\n" + "\n\n".join(alerts[:4]), chat_ids)


def get_crypto_index_summary(movers, sector_perf, usdt_inr):
    mcap, vol24, btc_dom, eth_dom, usdt_dom, fng = get_global_macro_metrics()
    lines = [
        "🌐 GLOBAL CRYPTO MARKET A-TO-Z REPORT",
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"💰 Total Market Cap: {mcap}",
        f"🔄 24h Global Volume: {vol24}",
        f"👑 Dominance: BTC {btc_dom} | ETH {eth_dom} | USDT {usdt_dom}",
        f"😱 Fear & Greed Index: {fng}",
        f"💱 Live USDT/INR Rate: ₹{usdt_inr}",
        "━━━━━━━━━━━━━━━━━━━━━━",
        "📊 TOP 7 CRYPTO INDEX COINS:"
    ]
    btc_chg = 0.0
    alt_chgs = []

    for ticker, name in CRYPTO_INDICES.items():
        if ticker in movers:
            curr, chg = movers[ticker]
            if ticker == "BTC-USD":
                btc_chg = chg
            else:
                alt_chgs.append(chg)
            icon = "🟢" if chg >= 0 else "🔴"
            lines.append(f"{icon} {name}: {fmt_price(curr)} ({chg:+.2f}%)")

    avg_alt = sum(alt_chgs) / len(alt_chgs) if alt_chgs else 0.0
    if btc_chg > 1.5 and avg_alt > btc_chg:
        mood = "STRONG ALTSEASON (Altcoins Outperforming)"
    elif btc_chg > 0.5:
        mood = "BULLISH (Uptrend Active)"
    elif btc_chg < -2.0:
        mood = "BTC CRASH / HEAVY SELLING (Altcoin Buy Blocked)"
    elif btc_chg < -0.8:
        mood = "BEARISH PRESSURE"
    else:
        mood = "SIDEWAYS / CONSOLIDATION"

    sorted_m = sorted(movers.items(), key=lambda x: x[1][1], reverse=True)
    top_g = ", ".join([f"{k.replace('-USD','')}({v[1]:+.1f}%)" for k, v in sorted_m[:3]]) if sorted_m else "N/A"
    top_l = ", ".join([f"{k.replace('-USD','')}({v[1]:+.1f}%)" for k, v in sorted_m[-3:]]) if sorted_m else "N/A"

    sector_avgs = {sec: round(sum(vals)/len(vals), 2) for sec, vals in sector_perf.items() if vals}
    hot_sector = max(sector_avgs.items(), key=lambda x: x[1]) if sector_avgs else ("N/A", 0.0)

    lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    lines.append(f"🧭 Market Mood: {mood}")
    lines.append(f"🔥 Leading Sector: {hot_sector[0]} ({hot_sector[1]:+.2f}%)")
    lines.append(f"🚀 Top Gainers (24h): {top_g}")
    lines.append(f"🔻 Top Losers (24h): {top_l}")
    return "\n".join(lines)


def analyze_coin(ticker, category, usdt_inr, movers, sector_perf, btc_chg_24h):
    try:
        df = yf.download(ticker, period="30d", interval="1h", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if len(df) < 210:
            return None

        close, high, low, vol = df["Close"], df["High"], df["Low"], df["Volume"]
        curr_price = float(close.iloc[-1])
        prev_1h = float(close.iloc[-2])
        prev_24h = float(close.iloc[-25])
        chg_1h = ((curr_price - prev_1h) / prev_1h) * 100
        chg_24h = ((curr_price - prev_24h) / prev_24h) * 100

        movers[ticker] = (curr_price, chg_24h)
        main_sec = category.split("/")[0].strip()
        sector_perf.setdefault(main_sec, []).append(chg_24h)

        # EMA 9, EMA 15, EMA 50, EMA 200
        ema9 = float(close.ewm(span=9, adjust=False).mean().iloc[-1])
        ema15 = float(close.ewm(span=15, adjust=False).mean().iloc[-1])
        ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
        ema200 = float(close.ewm(span=200, adjust=False).mean().iloc[-1])
        rsi = float(compute_rsi(close, 14).iloc[-1])
        adx, atr = compute_adx_atr(df, 14)

        # SR Channel (10) + EMA Cross (9, 15) Check
        sr_ema = get_sr_channel_10_and_ema_cross(df)

        # 24H Rolling VWAP
        tp = (high + low + close) / 3
        vwap_24h = float((tp.iloc[-24:] * vol.iloc[-24:]).sum() / max(vol.iloc[-24:].sum(), 1e-9))

        # 4H Higher Timeframe Confirmation
        df_4h = df.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        ema9_4h = float(df_4h["Close"].ewm(span=9, adjust=False).mean().iloc[-1])
        ema15_4h = float(df_4h["Close"].ewm(span=15, adjust=False).mean().iloc[-1])
        ema50_4h = float(df_4h["Close"].ewm(span=50, adjust=False).mean().iloc[-1])
        htf_bull = curr_price > ema9_4h > ema15_4h > ema50_4h
        htf_bear = curr_price < ema9_4h < ema15_4h < ema50_4h

        avg_vol_20 = float(vol.iloc[-21:-1].mean())
        vol_ratio = float(vol.iloc[-1]) / avg_vol_20 if avg_vol_20 > 0 else 0

        high_14d, low_14d = float(high.iloc[-336:].max()), float(low.iloc[-336:].min())
        prev_20h_high = float(high.iloc[-21:-1].max())
        prev_20h_low = float(low.iloc[-21:-1].min())

        side = None
        trigger_type = "A+ EMA 9/15 MULTI-TIMEFRAME BREAKOUT"
        score = 0

        # Bullish Setup (EMA 9 > EMA 15 > EMA 50 > EMA 200 + VWAP + BTC Crash Guard)
        if (curr_price > ema9 > ema15 > ema50) and (curr_price > ema200) and (curr_price > vwap_24h):
            if (54 <= rsi <= 72) and (adx >= 20) and (vol_ratio >= CFG["min_vol_ratio"]) and (curr_price >= prev_20h_high * 0.996):
                if ticker == "BTC-USD" or btc_chg_24h > -2.5:
                    side = "BUY"
                    score = 75 + (15 if htf_bull else 5) + min(10, int((vol_ratio - 1.5) * 5))

        # Bearish Setup (EMA 9 < EMA 15 < EMA 50 < EMA 200 + VWAP)
        elif (curr_price < ema9 < ema15 < ema50) and (curr_price < ema200) and (curr_price < vwap_24h):
            if (28 <= rsi <= 46) and (adx >= 20) and (vol_ratio >= CFG["min_vol_ratio"]) and (curr_price <= prev_20h_low * 1.004):
                side = "SELL"
                score = 75 + (15 if htf_bear else 5) + min(10, int((vol_ratio - 1.5) * 5))

        # ADDED: Confirmed SR Channel (10) + EMA Cross (9, 15) Signal Trigger
        if not side and (sr_ema["res_breakout"] or sr_ema["fresh_bull_cross"]) and (ema9 > ema15) and (curr_price > ema50) and (curr_price > vwap_24h):
            if (50 <= rsi <= 72) and (adx >= 18) and (ticker == "BTC-USD" or btc_chg_24h > -2.5):
                side = "BUY"
                trigger_type = f"📊 SR CHANNEL (10) + EMA (9,15) CONFIRMED BUY ({sr_ema['sr_status']})"
                score = 84 + (10 if htf_bull else 4)

        elif not side and (sr_ema["sup_breakdown"] or sr_ema["fresh_bear_cross"]) and (ema9 < ema15) and (curr_price < ema50) and (curr_price < vwap_24h):
            if (28 <= rsi <= 50) and (adx >= 18):
                side = "SELL"
                trigger_type = f"📊 SR CHANNEL (10) + EMA (9,15) CONFIRMED SELL ({sr_ema['sr_status']})"
                score = 84 + (10 if htf_bear else 4)

        # Whale Shock Override
        if not side and vol_ratio >= CFG["whale_vol_ratio"] and abs(chg_1h) >= 3.5:
            side = "BUY" if chg_1h > 0 else "SELL"
            trigger_type = "🚨 WHALE VOLUME SHOCK"
            score = 88

        if side:
            sl, t1, t2, sl_pct, sl_note = calculate_crypto_anti_hunt_sl(df, curr_price, side, atr)
            cap_usdt = round(CFG["capital_inr"] / usdt_inr, 2)
            qty = round(cap_usdt / curr_price, 6)
            return {
                "side": side, "trigger": trigger_type, "score": min(100, score),
                "symbol": ticker.replace("-USD", "/USDT"), "category": category,
                "price": curr_price, "inr_price": round(curr_price * usdt_inr, 2),
                "cap_usdt": cap_usdt, "qty": qty,
                "chg_1h": round(chg_1h, 2), "chg_24h": round(chg_24h, 2),
                "rsi": round(rsi, 1), "adx": round(adx, 1), "vol_ratio": round(vol_ratio, 1),
                "vwap": vwap_24h, "htf_trend": "4H BULLISH ✅" if htf_bull else ("4H BEARISH ✅" if htf_bear else "4H NEUTRAL"),
                "ema9": ema9, "ema15": ema15, "ema50": ema50, "ema200": ema200,
                "high_14d": high_14d, "low_14d": low_14d,
                "support": prev_20h_low, "resistance": prev_20h_high,
                "sr_status": sr_ema["sr_status"],
                "sr_res_zone": f"{fmt_price(sr_ema['res_bottom'])} – {fmt_price(sr_ema['res_top'])}",
                "sr_sup_zone": f"{fmt_price(sr_ema['sup_bottom'])} – {fmt_price(sr_ema['sup_top'])}",
                "sl": sl, "sl_pct": sl_pct, "sl_note": sl_note, "t1": t1, "t2": t2
            }
    except Exception:
        pass
    return None


def track_crypto_trades(state, chat_ids):
    closed = []
    trades = state.get("active_trades", {})
    for ticker, trade in list(trades.items()):
        try:
            df = yf.download(ticker, period="1d", interval="15m", progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if df.empty:
                continue
            ltp = float(df["Close"].iloc[-1])
            sym = ticker.replace("-USD", "/USDT")
            side = trade.get("side", "BUY")

            t1_hit = (ltp >= trade["t1"]) if side == "BUY" else (ltp <= trade["t1"])
            t2_hit = (ltp >= trade["t2"]) if side == "BUY" else (ltp <= trade["t2"])
            sl_hit = (ltp <= trade["sl"]) if side == "BUY" else (ltp >= trade["sl"])

            if t2_hit:
                notify(f"🏆 CRYPTO {side} TARGET 2 HIT! | {sym}\nEntry: {fmt_price(trade['entry'])} -> Exit: {fmt_price(ltp)}\n💰 Poora profit book karein!", chat_ids)
                closed.append(ticker)
            elif t1_hit and not trade.get("t1_hit"):
                trade["t1_hit"] = True
                trade["sl"] = trade["entry"]
                notify(f"🎯 CRYPTO {side} TARGET 1 HIT! | {sym}\nEntry: {fmt_price(trade['entry'])} -> Current: {fmt_price(ltp)}\n✅ 50% Profit book karein! SL automatically Entry ({fmt_price(trade['entry'])}) par trail ho gaya hai.", chat_ids)
            elif sl_hit:
                status = "BREAKEVEN TRAIL EXIT" if trade.get("t1_hit") else "ANTI-HUNT STOP-LOSS HIT"
                notify(f"🛑 {status} | {sym}\nEntry: {fmt_price(trade['entry'])} -> Exit: {fmt_price(ltp)}", chat_ids)
                closed.append(ticker)
        except Exception:
            pass

    for ticker in closed:
        del trades[ticker]


def main():
    state = load_state()
    chat_ids, commands = process_telegram_updates(state)
    usdt_inr = get_live_usdt_inr()
    n = now_ist()
    today_str = n.strftime("%Y-%m-%d")
    now_ts = int(dt.datetime.now(dt.timezone.utc).timestamp())

    track_crypto_trades(state, chat_ids)

    movers = {}
    sector_perf = {}
    pending_signals = []

    btc_res = analyze_coin("BTC-USD", COINS["BTC-USD"], usdt_inr, movers, sector_perf, 0.0)
    btc_chg_24h = movers.get("BTC-USD", (0, 0.0))[1]
    if btc_res and (now_ts - state["alerted_cooldown"].get("BTC-USD", 0)) >= (CFG["cooldown_hours"] * 3600):
        if "BTC-USD" not in state["active_trades"] and len(state["active_trades"]) < CFG["max_active_trades"]:
            state["alerted_cooldown"]["BTC-USD"] = now_ts
            state["active_trades"]["BTC-USD"] = {"side": btc_res["side"], "entry": btc_res["price"], "sl": btc_res["sl"], "t1": btc_res["t1"], "t2": btc_res["t2"], "t1_hit": False}
            pending_signals.append(btc_res)

    for ticker, category in COINS.items():
        if ticker == "BTC-USD":
            continue
        res = analyze_coin(ticker, category, usdt_inr, movers, sector_perf, btc_chg_24h)
        last_alert = state["alerted_cooldown"].get(ticker, 0)
        if res and (now_ts - last_alert) >= (CFG["cooldown_hours"] * 3600):
            if ticker not in state["active_trades"] and len(state["active_trades"]) < CFG["max_active_trades"]:
                state["alerted_cooldown"][ticker] = now_ts
                state["active_trades"][ticker] = {"side": res["side"], "entry": res["price"], "sl": res["sl"], "t1": res["t1"], "t2": res["t2"], "t1_hit": False}
                pending_signals.append(res)

    if not state["init"]:
        state["init"] = True
        notify("🚀 JS CRYPTO A-TO-Z BOT LIVE (24x7)!\n✅ EMA Cross (9, 15) + SR Channel (10) + 4H/1H + VWAP + ADX + BTC Guard\n✅ 4-Layer Anti-Hunt Stop-Loss + Auto Breakeven Trailing SL\n✅ Commands: /report | /positions | /status", chat_ids)
        notify(get_crypto_index_summary(movers, sector_perf, usdt_inr), chat_ids)

    for cid, cmd in commands:
        if cmd in ("/start", "/status"):
            active_cnt = len(state["active_trades"])
            notify(f"✅ JS Crypto A-to-Z Bot Active (24x7)\n🕒 Time: {n:%d-%b %I:%M %p IST}\n📌 Active Trades: {active_cnt}/{CFG['max_active_trades']}\n💱 USDT/INR: ₹{usdt_inr}", [cid])
        elif cmd == "/report":
            notify(get_crypto_index_summary(movers, sector_perf, usdt_inr), [cid])
        elif cmd == "/positions":
            if state["active_trades"]:
                pos_lines = ["📌 ACTIVE CRYPTO POSITIONS:"]
                for k, v in state["active_trades"].items():
                    pos_lines.append(f"• {k.replace('-USD','/USDT')} ({v['side']}) | Entry: {fmt_price(v['entry'])} | SL: {fmt_price(v['sl'])} | T1: {fmt_price(v['t1'])}")
                notify("\n".join(pos_lines), [cid])
            else:
                notify("📌 Abhi koi active crypto trade open nahi hai.", [cid])

    check_breaking_crypto_news(state, chat_ids)

    if n.hour == 9 and 0 <= n.minute <= 20 and state["morning_date"] != today_str:
        state["morning_date"] = today_str
        notify("🌅 GOOD MORNING CRYPTO TRADER!\n\n" + get_crypto_index_summary(movers, sector_perf, usdt_inr), chat_ids)

    if n.hour == 21 and 0 <= n.minute <= 20 and state["night_date"] != today_str:
        state["night_date"] = today_str
        active_list = ", ".join([f"{k.replace('-USD', '')}({v.get('side','BUY')})" for k, v in state["active_trades"].items()]) or "None"
        notify("🌙 NIGHT CRYPTO MARKET UPDATE\n\n" + get_crypto_index_summary(movers, sector_perf, usdt_inr) + f"\n\n📌 Active Crypto Positions: {active_list}", chat_ids)

    for res in pending_signals:
        side_icon = "🟢 CONFIRMED BUY (LONG)" if res["side"] == "BUY" else "🔴 CONFIRMED SELL (SHORT)"
        msg = (
            f"{side_icon} | Score: {res['score']}/100\n"
            f"⚡ Trigger: {res['trigger']}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🪙 Coin: {res['symbol']} ({res['category']})\n"
            f"📍 ENTRY: {fmt_price(res['price'])} (~₹{res['inr_price']:,}) [1h: {res['chg_1h']:+.2f}% | 24h: {res['chg_24h']:+.2f}%]\n"
            f"💰 Budget Plan (₹{int(CFG['capital_inr'])} / ~${res['cap_usdt']}): Qty {res['qty']}\n"
            f"🛡️ SMART ANTI-HUNT SL: {fmt_price(res['sl'])} (-{res['sl_pct']}%)\n"
            f"   ({res['sl_note']})\n"
            f"🎯 TARGET 1: {fmt_price(res['t1'])} (50% Book + Auto Trail SL)\n"
            f"🏆 TARGET 2: {fmt_price(res['t2'])} (Full Exit)\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📋 COIN A-TO-Z INSTITUTIONAL DATA:\n"
            f"• SR Channel (10): {res['sr_status']}\n"
            f"• SR Resistance (Red): {res['sr_res_zone']} | SR Support (Green): {res['sr_sup_zone']}\n"
            f"• HTF Trend: {res['htf_trend']} | VWAP: {fmt_price(res['vwap'])}\n"
            f"• Momentum: ADX {res['adx']} | RSI {res['rsi']} | Vol {res['vol_ratio']}x\n"
            f"• EMAs: 9E {fmt_price(res['ema9'])} | 15E {fmt_price(res['ema15'])} | 50E {fmt_price(res['ema50'])} | 200E {fmt_price(res['ema200'])}\n"
            f"• 14D Range: {fmt_price(res['low_14d'])} – {fmt_price(res['high_14d'])}\n"
            f"• Key Levels: Support {fmt_price(res['support'])} | Resistance {fmt_price(res['resistance'])}"
        )
        notify(msg, chat_ids)

    save_state(state)


if __name__ == "__main__":
    main()
