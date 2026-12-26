#!/usr/bin/env python3
"""Collects fresh Telegram MTProto proxies from public channels for nardboon.com.

Runs on Public GitHub Actions (unlimited free minutes, outside Iran).
Reads each channel's public t.me/s/<name> page and writes site-proxies.json in the exact
schema expected by Nardbon Core (includes/proxies.php).
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

OUT = 'site-proxies.json'
UA = 'Mozilla/5.0 (compatible; NardbonProxyList/1.0)'
DEFAULT_CHANNELS = ['iRoProxy', 'Myporoxy', 'ProxyMTProto', 'Cheetah_MTP']
LIMIT = int(os.environ.get('PROXY_LIMIT', '80'))

HOST = re.compile(r'^[A-Za-z0-9.-]{3,253}$')
SECRET = re.compile(r'^[A-Za-z0-9_=+/-]{16,400}$')
LINK = re.compile(r'''(?:tg://proxy|https?://t\.me/proxy)\?[^"'<>\s]+''')


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read().decode('utf-8', 'replace')


def parse(link):
    prev = None
    while prev != link:
        prev, link = link, html.unescape(link)
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)
    server, port, secret = (q.get(k, [''])[0].strip() for k in ('server', 'port', 'secret'))
    if not (HOST.match(server) and port.isdigit() and 0 < int(port) < 65536 and SECRET.match(secret)):
        return None
    return {'server': server.lower().rstrip('.'), 'port': int(port), 'secret': secret}


def channel_proxies(name):
    page = get('https://t.me/s/' + urllib.parse.quote(name))
    out = []
    for block in page.split('tgme_widget_message_wrap')[1:]:
        t = re.search(r'<time[^>]+datetime="([^"]+)"', block)
        ts = 0
        if t:
            try:
                ts = int(time.mktime(time.strptime(t.group(1)[:19], '%Y-%m-%dT%H:%M:%S')) - time.timezone)
            except ValueError:
                ts = 0
        for link in LINK.findall(block):
            p = parse(link)
            if p:
                p.update(time=ts, channel=name)
                out.append(p)
    return out


def main():
    raw_env = os.environ.get('PROXY_CHANNELS', '').strip()
    channels = [c.strip() for c in raw_env.split(',') if c.strip()] if raw_env else list(DEFAULT_CHANNELS)
    old = {}
    if os.path.exists(OUT):
        try:
            with open(OUT, encoding='utf-8') as f:
                old = json.load(f)
        except Exception:
            old = {}

    seen, items, errors = set(), [], {}
    for raw in channels:
        name = re.sub(r'^(?:https?://)?(?:t\.me/(?:s/)?|@)', '', raw.strip()).strip('/')
        if not re.match(r'^[A-Za-z0-9_]{4,64}$', name):
            continue
        try:
            items += channel_proxies(name)
        except Exception as e:
            errors[name] = str(e)[:200]

    items.sort(key=lambda p: p['time'], reverse=True)
    proxies = []
    for p in items:
        key = (p['server'], p['port'], p['secret'])
        if key not in seen:
            seen.add(key)
            proxies.append(p)
    proxies = proxies[:LIMIT]

    if not proxies and old.get('proxies'):
        print('nothing found; keeping previous list', errors)
        return 0

    data = {
        'generated': int(time.time()),
        'channels': channels,
        'count': len(proxies),
        'errors': errors,
        'proxies': proxies,
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f'{len(proxies)} proxies from {len(channels)} channels', errors)
    return 0


if __name__ == '__main__':
    sys.exit(main())
