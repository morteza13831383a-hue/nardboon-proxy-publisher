#!/usr/bin/env python3
"""Scrapes public Telegram channels for MTProto proxies and V2Ray configs and publishes new items."""
import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

SOURCE_CHANNELS = [
    "proxymtprotoir",
    "pr_kc",
    "TProxyRU",
    "iRoProxy",
    "iMTProto",
    "TelMTProto",
    "Myporoxy",
    "ProxyMTProto",
    "Cheetah_MTP",
]

TARGET_CHATS = [
    c.strip()
    for c in os.environ.get("TARGET_CHATS", "@freevpnforirano,@freeproxyiran1").split(",")
    if c.strip()
]
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
SITE_URL = os.environ.get("SITE_URL", "https://nardboon.com").strip()
CHANNEL_TAG = os.environ.get("CHANNEL_TAG", "@freevpnforirano").strip()
MAX_PER_RUN = max(1, min(20, int(os.environ.get("MAX_PER_RUN", "5"))))
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
MAX_STATE = 1500
UA = "Mozilla/5.0 (compatible; NardbonProxyPublisher/1.0)"

HOST_RE = re.compile(r"^[A-Za-z0-9.-]{3,253}$")
SECRET_RE = re.compile(r"^[A-Za-z0-9_=+/-]{16,400}$")
PROXY_RE = re.compile(r"(?:tg://proxy|https?://t\.me/proxy)\?[^\"'<>\s]+")
CONFIG_RE = re.compile(
    r"(?:vless|vmess|trojan|ss|hy2|hysteria2)://[^\s\"'<>]+"
)


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read().decode("utf-8", "replace")


def unescape_all(text):
    prev = None
    while prev != text:
        prev, text = text, html.unescape(text)
    return text


def normalize_proxy(raw_link):
    link = unescape_all(raw_link)
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)
    server, port, secret = (
        q.get(k, [""])[0].strip() for k in ("server", "port", "secret")
    )
    if not (
        HOST_RE.match(server)
        and port.isdigit()
        and 0 < int(port) < 65536
        and SECRET_RE.match(secret)
    ):
        return None
    server = server.lower().rstrip(".")
    canonical = (
        f"https://t.me/proxy?server={urllib.parse.quote(server)}"
        f"&port={int(port)}&secret={urllib.parse.quote(secret, safe='_-')}"
    )
    key = "p:" + hashlib.sha1(f"{server}:{int(port)}:{secret}".encode()).hexdigest()[:16]
    return {"kind": "proxy", "key": key, "value": canonical}


def normalize_config(raw_cfg):
    cfg = unescape_all(raw_cfg).strip().rstrip(".,;)")
    if len(cfg) < 20 or len(cfg) > 1500:
        return None
    base = cfg.split("#", 1)[0]
    key = "c:" + hashlib.sha1(base.encode("utf-8", "replace")).hexdigest()[:16]
    return {"kind": "config", "key": key, "value": cfg}


def scrape_channel(channel):
    page = fetch("https://t.me/s/" + urllib.parse.quote(channel))
    items = []
    for block in page.split("tgme_widget_message_wrap")[1:]:
        t_match = re.search(r'<time[^>]+datetime="([^"]+)"', block)
        ts = 0
        if t_match:
            try:
                ts = int(
                    time.mktime(
                        time.strptime(t_match.group(1)[:19], "%Y-%m-%dT%H:%M:%S")
                    )
                    - time.timezone
                )
            except ValueError:
                ts = 0

        for link in PROXY_RE.findall(block):
            item = normalize_proxy(link)
            if item:
                item["time"] = ts
                items.append(item)

        text_block = re.sub(r"<[^>]+>", "\n", block)
        for cfg in CONFIG_RE.findall(unescape_all(text_block)):
            item = normalize_config(cfg)
            if item:
                item["time"] = ts
                items.append(item)
    return items


def format_message(item):
    if item["kind"] == "proxy":
        return (
            "☑️ پروکسی ضد فیلتر و پر سرعت\n\n"
            f"{html.escape(item['value'])}\n\n"
            "🔘 لطفا پروکسی ها را برای دوستان خود هم ارسال کنید تا استفاده کنند🙏\n\n"
            f"🆔 {html.escape(CHANNEL_TAG)}\n"
            f"🌐 {html.escape(SITE_URL)}"
        )
    return (
        "☑️ کانفیگ پرسرعت و فعال\n\n"
        f"<code>{html.escape(item['value'])}</code>\n\n"
        "🔘 لطفا برای دوستان خود هم ارسال کنید تا استفاده کنند🙏\n\n"
        f"🆔 {html.escape(CHANNEL_TAG)}\n"
        f"🌐 {html.escape(SITE_URL)}"
    )


def send_telegram(chat_id, text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                data = json.loads(res.read().decode("utf-8", "replace"))
                if not data.get("ok"):
                    raise RuntimeError(data.get("description", "unknown error"))
                return
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")
            if err.code == 429 and attempt < 2:
                try:
                    wait = int(json.loads(body).get("parameters", {}).get("retry_after", 5))
                except Exception:
                    wait = 5
                time.sleep(min(wait + 1, 30))
                continue
            raise RuntimeError(f"HTTP {err.code}: {body}") from err
        except (urllib.error.URLError, TimeoutError, ConnectionResetError) as err:
            if attempt < 2:
                time.sleep(2)
                continue
            raise RuntimeError(f"Network error: {err}") from err


def load_state():
    if not os.path.exists(STATE_FILE):
        return []
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            return list(json.load(fh).get("seen", []))
    except Exception:
        return []


def save_state(seen_list):
    trimmed = seen_list[-MAX_STATE:]
    with open(STATE_FILE, "w", encoding="utf-8") as fh:
        json.dump({"seen": trimmed, "updated": int(time.time())}, fh, indent=2)
        fh.write("\n")


def main():
    if not BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set.")

    seen_list = load_state()
    seen_set = set(seen_list)
    collected = []

    for channel in SOURCE_CHANNELS:
        try:
            collected.extend(scrape_channel(channel))
        except Exception as exc:
            print(f"warn: {channel}: {exc}")

    collected.sort(key=lambda x: x["time"], reverse=True)
    to_send = []
    batch_keys = set()
    for item in collected:
        k = item["key"]
        if k in seen_set or k in batch_keys:
            continue
        batch_keys.add(k)
        to_send.append(item)
        if len(to_send) >= MAX_PER_RUN:
            break

    if not to_send:
        print("No new proxies or configs found.")
        return

    sent_count = 0
    for item in reversed(to_send):
        msg = format_message(item)
        all_ok = True
        for chat in TARGET_CHATS:
            try:
                send_telegram(chat, msg)
            except Exception as exc:
                print(f"error sending to {chat}: {exc}")
                all_ok = False
        if all_ok:
            seen_list.append(item["key"])
            sent_count += 1
        time.sleep(1.5)

    if sent_count:
        save_state(seen_list)
    print(f"Published {sent_count} new items.")


if __name__ == "__main__":
    main()
