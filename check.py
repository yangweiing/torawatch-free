import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

STATE_FILE = "state.json"
BOOKS_FILE = "books.txt"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
SOLD_OUT = "缺货或预约结束"
AVAILABLE_STATES = {"有现货", "可预约", "可购买"}


def now_bj():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")


def parse_bark_key(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    m = re.match(r"^https?://api\.day\.app/([^/?#]+)", s, re.I)
    if m:
        return m.group(1)
    return s.strip("/")


def send_bark(title: str, body: str, url: str = "", urgent: bool = True) -> bool:
    key = parse_bark_key(os.environ.get("BARK_KEY", ""))
    if not key:
        print("[WARN] 未配置 BARK_KEY，跳过推送:", title, body)
        return False
    payload = {
        "device_key": key,
        "title": title,
        "body": body,
        "group": "ToraWatch",
        "isArchive": "1",
    }
    if url:
        payload["url"] = url
    if urgent:
        payload["level"] = "timeSensitive"
        payload["call"] = "1"
        payload["sound"] = "alarm"

    req = urllib.request.Request(
        "https://api.day.app/push",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8", "replace"))
            ok = resp.status == 200 and res.get("code") == 200
            print(f"[BARK] {'OK' if ok else 'FAIL'}: {title} -> {res}")
            return ok
    except Exception as e:
        print(f"[BARK] ERROR: {e}")
        return False


def parse_book_link(raw_url: str):
    u = urllib.parse.urlparse(raw_url.strip())
    if u.scheme != "https" or not u.hostname:
        return None
    host = u.hostname.lower()

    # 1. 虎穴 (Toranoana)
    if host == "ecs.toranoana.jp":
        m = re.match(r"^/([^/]+)/ec/item/(\d{8,16})/?$", u.path)
        if m:
            return {
                "site": "虎穴",
                "id": "T" + m.group(2),
                "url": f"https://ecs.toranoana.jp/{m.group(1)}/ec/item/{m.group(2)}/",
            }

    # 2. BOOTH
    if host == "booth.pm" or host.endswith(".booth.pm"):
        m = re.match(r"^/(?:[a-z]{2}(?:-[A-Za-z]+)?/)?items/(\d{1,12})/?$", u.path)
        if m:
            return {
                "site": "BOOTH",
                "id": "B" + m.group(1),
                "url": f"https://booth.pm/ja/items/{m.group(1)}",
            }

    # 3. Melonbooks / Fromagee
    if host in ("www.melonbooks.co.jp", "melonbooks.co.jp"):
        if re.match(r"^(/fromagee)?/detail/detail\.php$", u.path):
            qs = urllib.parse.parse_qs(u.query)
            pid = (qs.get("product_id") or [""])[0]
            if re.match(r"^\d{1,12}$", pid):
                return {
                    "site": "Melonbooks",
                    "id": "M" + pid,
                    "url": f"https://www.melonbooks.co.jp{u.path}?product_id={pid}",
                }

    return None


def load_books():
    if not os.path.exists(BOOKS_FILE):
        return []
    books = []
    seen = set()
    with open(BOOKS_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" in line:
                name, url = [x.strip() for x in line.split("|", 1)]
            else:
                name, url = "", line
            info = parse_book_link(url)
            if not info:
                print(f"[SKIP] 无法识别的链接: {line}")
                continue
            if info["id"] in seen:
                continue
            seen.add(info["id"])
            info["name"] = (name or info["id"])[:64]
            books.append(info)
    return books


def fetch_html(url: str, use_proxy: bool = False) -> str:
    proxy_url = os.environ.get("PROXY_URL", "").strip() if use_proxy else ""
    if use_proxy:
        try:
            from curl_cffi import requests as cffi_requests

            proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
            r = cffi_requests.get(
                url,
                impersonate="chrome",
                proxies=proxies,
                headers={"Accept-Language": "ja-JP,ja;q=0.9"},
                timeout=20,
            )
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r.text
        except ImportError:
            pass

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ja-JP,ja;q=0.9",
        },
    )
    if proxy_url:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    else:
        opener = urllib.request.build_opener()
    with opener.open(req, timeout=20) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        return resp.read().decode("utf-8", "replace")


def strip_html(html: str) -> str:
    s = re.sub(r"<!--[\s\S]*?-->", "", html)
    s = re.sub(r"<(script|style|template)\b[^>]*>[\s\S]*?</\1>", "", s, flags=re.I)
    s = re.sub(r"<[^>]*>", " ", s)
    return unicodedata.normalize("NFKC", re.sub(r"\s+", " ", s)).strip()


def extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>([^<]*)</title>", html, re.I)
    return m.group(1).strip() if m else ""


def parse_toranoana(html: str, book: dict):
    title = extract_title(html)
    if re.search(r"年齢確認|Just a moment|Access Denied", title, re.I):
        raise RuntimeError("需要验证或限制访问")
    m = re.search(r"<section[^>]*product-detail\b", html, re.I)
    chunk = html[m.start() :] if m else html
    chunk = re.split(r"id=.recommend[0-9]|id=.kanrenitem", chunk)[0]
    text = strip_html(chunk)

    price = 0
    pm = re.search(r"([0-9,]+)\s*(?:円|Yen)", text, re.I)
    if pm:
        price = int(pm.group(1).replace(",", ""))

    state = None
    if re.search(r"[×╳]\s*[:：]\s*(?:在庫なし|売り切れ|Out of Stock|品切れ|予約終了)", text, re.I):
        state = SOLD_OUT
    elif re.search(r"[○〇◎△]\s*[:：]\s*(?:予約|Pre-?order)", text, re.I):
        state = "可预约"
    elif re.search(r"[○〇◎△]\s*[:：]\s*(?:在庫あり|残りわずか|In Stock)", text, re.I):
        state = "有现货"
    elif "カートに入れる" in text:
        state = "有现货"
    elif "予約する" in text:
        state = "可预约"

    if not state:
        raise RuntimeError("未能识别虎穴库存状态")

    name = book["name"]
    if name == book["id"] and title:
        name = title.split(" - ")[0][:64]
    return {"state": state, "price": price, "name": name}


def parse_booth_or_melon(html: str, book: dict):
    title = extract_title(html)
    if re.search(r"海外からのアクセス制限|アクセス拒否|Just a moment|Access Denied", title, re.I):
        raise RuntimeError("访问受限（海外限制或风控）")

    offers = []

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("availability"), str):
                offers.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for m in re.finditer(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>([\s\S]*?)</script>',
        html,
        re.I,
    ):
        try:
            d = json.loads(m.group(1))
            items = d if isinstance(d, list) else [d]
            for item in items:
                nodes = item.get("@graph", [item]) if isinstance(item, dict) else []
                for p in nodes:
                    if isinstance(p, dict) and p.get("@type") == "Product":
                        walk(p.get("offers"))
        except Exception:
            pass

    def avail(o):
        return o["availability"].rstrip("/").split("/")[-1]

    good = [o for o in offers if avail(o) in ("InStock", "LimitedAvailability", "PreOrder", "PreSale")]
    state = None
    price = 0
    if good:
        state = "可购买" if any(not avail(o).startswith("Pre") for o in good) else "可预约"
        raw_p = str(good[0].get("price") or good[0].get("lowPrice") or "0").replace(",", "")
        try:
            price = int(float(raw_p))
        except Exception:
            price = 0
    elif offers and all(avail(o) in ("OutOfStock", "SoldOut", "Discontinued") for o in offers):
        state = SOLD_OUT

    if not state and book["site"] == "Melonbooks" and re.search(r"メロンブックス|フロマージュブックス", title):
        area = strip_html(html).replace(" ", "")
        area = re.split(r"関連商品|おすすめ商品|この商品を買った", area)[0]
        a = re.search(r"通販在庫[:：]?[○〇◎△×]?([在残品予売取].{0,18})", area)
        if a:
            t = a.group(1)
            if re.match(r"^(在庫なし|品切れ|売り切れ|予約終了|予約受付終了)", t):
                state = SOLD_OUT
            elif re.match(r"^(在庫あり|残りわずか|在庫僅少)", t):
                state = "有现货"
            elif re.match(r"^予約受付中", t):
                state = "可预约"

    if not state:
        raise RuntimeError("未能识别库存状态")

    name = book["name"]
    if name == book["id"] and title:
        name = title[:64]
    return {"state": state, "price": price, "name": name}


def load_state():
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def main():
    if os.environ.get("TEST_BARK", "").lower() == "true":
        send_bark(
            "ToraWatch · 测试推送成功",
            f"GitHub 免费云端监控已就绪！({now_bj()})",
            "https://ecs.toranoana.jp/",
            urgent=True,
        )

    books = load_books()
    if not books:
        print("books.txt 里还没有配置商品链接。")
        return

    old_state = load_state()
    new_state = {}
    changed = False

    for b in books:
        prev = old_state.get(b["id"], {})
        prev_status = prev.get("state")
        try:
            html = fetch_html(b["url"], use_proxy=(b["site"] == "Melonbooks"))
            if b["site"] == "虎穴":
                info = parse_toranoana(html, b)
            else:
                info = parse_booth_or_melon(html, b)

            cur_status = info["state"]
            price_str = f"¥{info['price']} · " if info["price"] else ""
            print(f"[OK] [{b['site']}] {info['name']} -> {cur_status} ({price_str.strip(' ·')})")

            # 状态变成可买/有现货/可预约（包括首次检测就有货，或从缺货变为有货）
            if cur_status in AVAILABLE_STATES and prev_status != cur_status:
                send_bark(
                    f"{b['site']} · {cur_status}",
                    f"{info['name']} · {price_str}点通知直达商品页！",
                    b["url"],
                    urgent=True,
                )

            if prev_status != cur_status:
                changed = True

            new_state[b["id"]] = {
                "site": b["site"],
                "name": info["name"],
                "state": cur_status,
                "price": info["price"],
                "url": b["url"],
                "updated": now_bj(),
            }
        except Exception as e:
            print(f"[ERR] [{b['site']}] {b['name']} -> {e}")
            fails = prev.get("fails", 0) + 1
            if fails == 3:
                send_bark(
                    f"{b['site']} · 连续检查失败",
                    f"{b['name']} 连续 3 次无法读取：{e}",
                    b["url"],
                    urgent=False,
                )
            new_state[b["id"]] = {
                **prev,
                "site": b["site"],
                "name": b["name"],
                "url": b["url"],
                "fails": fails,
                "last_error": str(e),
                "updated": now_bj(),
            }

    if changed or set(old_state.keys()) != set(new_state.keys()):
        save_state(new_state)
        print("[STATE] 状态有变化，已更新 state.json")
    else:
        print("[STATE] 所有商品状态未变，无需提交")


if __name__ == "__main__":
    main()
