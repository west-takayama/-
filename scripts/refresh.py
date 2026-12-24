"""番組の公開RSSから data/episodes.json を作り直す。

使い方: python3 scripts/refresh.py [--feed-file RSSファイル]
回のIDは配信元が付けた guid をそのまま使う（番号のない回があるため、番号は鍵にしない）。
"""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/episodes.json'
RSS = 'https://anchor.fm/s/10b7b57e4/podcast/rss'
ITUNES = '{http://www.itunes.com/dtds/podcast-1.0.dtd}'
GUID = re.compile(r'[0-9A-Za-z][0-9A-Za-z._-]{0,79}')


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.blocked = [], 0

    def handle_starttag(self, tag, attrs):
        self.blocked += tag in ('script', 'style')
        if tag in ('p', 'br', 'li', 'div'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        self.blocked -= tag in ('script', 'style') and self.blocked > 0

    def handle_data(self, data):
        if not self.blocked:
            self.parts.append(data)


def plain(value):
    parser = PlainText()
    parser.feed(value or '')
    parser.close()
    return '\n'.join(line.strip() for line in ''.join(parser.parts).splitlines() if line.strip())


def https_url(value):
    url = urlparse((value or '').strip())
    return url.geturl() if url.scheme == 'https' and url.netloc and '@' not in url.netloc else ''


def seconds(value):
    try:
        total = 0
        for part in (value or '0').strip().split(':'):
            total = total * 60 + int(part)
        return total
    except ValueError:
        return 0


def parse_feed(data, now=None):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('想定外のXML宣言')
    channel = ET.fromstring(data).find('channel')
    if channel is None or 'ブリッジラジオ' not in (channel.findtext('title') or ''):
        raise ValueError('番組のRSSではない')
    now = now or datetime.now(timezone.utc)
    episodes = {}
    for item in channel.findall('item'):
        guid = (item.findtext('guid') or '').strip()
        title = plain(item.findtext('title'))
        enclosure = item.find('enclosure')
        audio = https_url(enclosure.get('url')) if enclosure is not None else ''
        published = parsedate_to_datetime(item.findtext('pubDate') or '')
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if not GUID.fullmatch(guid) or not title or not audio or published > now or guid in episodes:
            continue
        # 「#1〜19」のような総集編の範囲は番号としない
        number = re.search(r'[#＃]\s*(\d+)(?![\d〜～~])', title)
        # 毎回同じ募集・リンク欄は載せない
        description = re.split(r'▼(?:感想|お便り|番組リンク)', plain(item.findtext('description')))[0].strip()
        episodes[guid] = {
            'id': guid,
            'number': int(number.group(1)) if number else None,
            'title': title,
            'publishedAt': published.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'durationSeconds': seconds(item.findtext(ITUNES + 'duration')),
            'description': description,
            'audioUrl': audio,
            'sourceUrl': https_url(item.findtext('link')),
        }
    if not episodes:
        raise ValueError('公開中の回が1件もない')
    return sorted(episodes.values(), key=lambda e: (e['publishedAt'], e['id']), reverse=True)


def update(episodes, path=DATA):
    if path.exists():
        before = len(json.loads(path.read_text(encoding='utf-8'))['episodes'])
        if len(episodes) < before * 0.9:
            raise ValueError(f'回の数が急に減った（{before} → {len(episodes)}）ため、更新を中止')
    text = json.dumps({'source': RSS, 'episodes': episodes}, ensure_ascii=False, indent=1) + '\n'
    path.parent.mkdir(exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--feed-file')
    args = parser.parse_args()
    if args.feed_file:
        data = Path(args.feed_file).read_bytes()
    else:
        with urlopen(Request(RSS, headers={'User-Agent': 'BridgeRadioSite/2.0'}), timeout=30) as response:
            data = response.read(8_000_000)
    episodes = parse_feed(data)
    update(episodes)
    print(f"{len(episodes)}回を保存（{episodes[-1]['publishedAt'][:10]} 〜 {episodes[0]['publishedAt'][:10]}）")


if __name__ == '__main__':
    main()
