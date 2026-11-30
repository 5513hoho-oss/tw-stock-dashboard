import json
import ssl
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta

TW_TZ = timezone(timedelta(hours=8))

STOCKS = [
    {"code": "0050",   "yahoo": "0050.TW",   "name": "元大台灣50",     "style": "steady",   "yield": 3.4, "tag": "市值型龍頭", "desc": "一次買進台灣前 50 大上市公司，跟著台灣經濟長期成長，最適合新手當作第一檔核心配置。"},
    {"code": "006208", "yahoo": "006208.TW", "name": "富邦台50",       "style": "steady",   "yield": 3.3, "tag": "低內扣市值型", "desc": "追蹤指數與 0050 相同，內扣管理費更低、單價更親民，小資族定期定額首選。"},
    {"code": "00878",  "yahoo": "00878.TW",  "name": "國泰永續高股息", "style": "dividend", "yield": 6.8, "tag": "季配息人氣王", "desc": "結合 ESG 與高股息選股，波動度相對溫和，每季穩定配息，適合想建立現金流的新手。"},
    {"code": "0056",   "yahoo": "0056.TW",   "name": "元大高股息",     "style": "dividend", "yield": 7.2, "tag": "老牌高股息", "desc": "台灣歷史最悠久的高股息 ETF，預測未來一年殖利率最高的 50 檔成分股。"},
    {"code": "00919",  "yahoo": "00919.TW",  "name": "群益台灣精選高息", "style": "dividend", "yield": 8.5, "tag": "高殖利率季配", "desc": "精準鎖定已宣告高股利之企業，近年配息表現亮眼，適合追求較高息收的族群。"},
    {"code": "00713",  "yahoo": "00713.TW",  "name": "元大台灣高息低波", "style": "steady",   "yield": 6.1, "tag": "抗跌低波動", "desc": "兼具高股息與低波動特性，大盤下跌時通常較抗跌，適合保守型投資人。"},
    {"code": "2330",   "yahoo": "2330.TW",   "name": "台積電",         "style": "growth",   "yield": 1.6, "tag": "護國神山", "desc": "全球晶圓代工龍頭，受惠 AI 與高效能運算長期趨勢，波動較 ETF 大，建議用零股分批買進。"},
    {"code": "2884",   "yahoo": "2884.TW",   "name": "玉山金",         "style": "dividend", "yield": 4.8, "tag": "存股族愛用金融", "desc": "經營穩健且股利政策透明，單價親民，是許多小資族每月存零股的入門金融股。"},
    {"code": "00679B", "yahoo": "00679B.TWO","name": "元大美債20年",   "style": "steady",   "yield": 4.3, "tag": "避險資產配置", "desc": "投資美國政府長天期公債，通常與股市呈負相關，適合用來平衡股票部位的波動風險。"}
]

def fetch_yahoo_chart(symbol, interval="5m", range_str="1d"):
    encoded = urllib.parse.quote(symbol)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval={interval}&range={range_str}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["chart"]["result"][0]

def parse_range_data(symbol, interval, range_str, time_fmt):
    res = fetch_yahoo_chart(symbol, interval=interval, range_str=range_str)
    meta = res["meta"]
    timestamps = res.get("timestamp", [])
    closes = res["indicators"]["quote"][0]["close"]

    labels = []
    points = []
    for ts, val in zip(timestamps, closes):
        if val is not None:
            labels.append(datetime.fromtimestamp(ts, TW_TZ).strftime(time_fmt))
            points.append(round(val, 2))

    current_price = round(meta.get("regularMarketPrice") or (points[-1] if points else 0), 2)
    if range_str == "1d":
        base_price = round(meta.get("chartPreviousClose") or meta.get("previousClose") or (points[0] if points else current_price), 2)
    else:
        base_price = points[0] if points else current_price

    open_price = points[0] if points else current_price
    change = round(current_price - base_price, 2)
    change_pct = round((change / base_price) * 100, 2) if base_price else 0

    return {
        "base_price": base_price,
        "open": open_price,
        "current": current_price,
        "change": change,
        "change_pct": change_pct,
        "labels": labels,
        "points": points
    }

def fetch_institutional_investors(now_tw):
    """抓取證交所三大法人買賣超金額（換算為億元），若遇假日則自動往前找最近交易日"""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for days_back in range(7):
        target_dt = now_tw - timedelta(days=days_back)
        if target_dt.weekday() >= 5:  # 跳過週六日
            continue
        date_str = target_dt.strftime("%Y%m%d")
        url = f"https://www.twse.com.tw/rwd/zh/fund/BFI82U?type=day&dayDate={date_str}&response=json"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "application/json"
        })
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("stat") == "OK" and data.get("data"):
                    foreign = 0.0
                    trust = 0.0
                    dealer = 0.0
                    total = 0.0
                    for row in data["data"]:
                        name = row[0].strip()
                        # 第 4 欄 (index 3) 為買賣差額（元），除以 1e8 轉為「億元」
                        diff_yi = round(float(row[3].replace(",", "")) / 100000000, 2)
if ("外陸資" in name or "外資" in name) and "自營商" not in name:
                            foreign += diff_yi
                        elif "外資自營商" in name:
                            foreign += diff_yi
                        elif "投信" in name:
                            trust = diff_yi
                        elif "自營商" in name and "外資" not in name:
                            dealer += diff_yi
                        elif "合計" in name:
                            total = diff_yi

                    return {
                        "date": target_dt.strftime("%Y/%m/%d"),
                        "foreign": round(foreign, 2),
                        "trust": round(trust, 2),
                        "dealer": round(dealer, 2),
                        "total": round(total, 2)
                    }
        except Exception as e:
            print(f"查詢 {date_str} 三大法人失敗: {e}")

    return None

def main():
    now_tw = datetime.now(TW_TZ)
    output = {
        "updated_at": now_tw.strftime("%Y-%m-%d %H:%M"),
        "market_ranges": {},
        "institutional": None,
        "stocks": []
    }

    try:
        output["market_ranges"]["1d"] = parse_range_data("^TWII", "5m", "1d", "%H:%M")
        output["market_ranges"]["5d"] = parse_range_data("^TWII", "1h", "5d", "%m/%d %H:%M")
        output["market_ranges"]["1mo"] = parse_range_data("^TWII", "1d", "1mo", "%m/%d")
    except Exception as e:
        print(f"抓取大盤失敗: {e}")

    # 抓取三大法人買賣超
    inst_data = fetch_institutional_investors(now_tw)
    if inst_data:
        output["institutional"] = inst_data
        print(f"三大法人更新成功 ({inst_data['date']}): 外資 {inst_data['foreign']} 億, 投信 {inst_data['trust']} 億, 自營商 {inst_data['dealer']} 億")

    # 抓取 9 檔股票/ETF 最新報價與近 30 日歷史走勢
    for item in STOCKS:
        try:
            res = fetch_yahoo_chart(item["yahoo"], interval="1d", range_str="1mo")
            meta = res["meta"]
            timestamps = res.get("timestamp", [])
            closes = res["indicators"]["quote"][0]["close"]

            hist_labels = []
            hist_points = []
            for ts, val in zip(timestamps, closes):
                if val is not None:
                    hist_labels.append(datetime.fromtimestamp(ts, TW_TZ).strftime("%m/%d"))
                    hist_points.append(round(val, 2))

            price = round(meta.get("regularMarketPrice") or (hist_points[-1] if hist_points else 0), 2)
            prev = meta.get("chartPreviousClose") or meta.get("previousClose") or (hist_points[-2] if len(hist_points) >= 2 else price)
            chg_pct = round(((price - prev) / prev) * 100, 2) if prev else 0

            output["stocks"].append({
                "code": item["code"],
                "yahoo": item["yahoo"],
                "name": item["name"],
                "style": item["style"],
                "price": price,
                "change_pct": chg_pct,
                "yield": item["yield"],
                "tag": item["tag"],
                "desc": item["desc"],
                "history_labels": hist_labels,
                "history_points": hist_points
            })
        except Exception as e:
            print(f"抓取 {item['code']} 失敗: {e}")

    with open("stock_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("stock_data.json 含三大法人與個股走勢更新完成！")

if __name__ == "__main__":
    main()
