"""公開物の試験。先に python3 scripts/build.py を実行しておく。

使い方: python3 -m unittest discover -s tests
"""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
sys.path.insert(0, str(ROOT / 'scripts'))
from build import BASE, PUBLIC  # noqa: E402
from refresh import parse_feed, plain, update  # noqa: E402

EPISODES = json.loads((ROOT / 'data/episodes.json').read_text(encoding='utf-8'))['episodes']
HOME = (DIST / 'index.html').read_text(encoding='utf-8')
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


class Doc(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links, self.ids, self.meta, self.canonical, self.h1, self.schema, self.ld = [], [], {}, [], 0, [], False
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.h1 += tag == 'h1'
        self.ids += [a['id']] if a.get('id') else []
        self.links += [a[k] for k in ('href', 'src') if a.get(k)]
        if tag == 'meta':
            self.meta[a.get('property') or a.get('name')] = a.get('content')
        if a.get('rel') == 'canonical':
            self.canonical.append(a['href'])
        self.ld = a.get('type') == 'application/ld+json'

    def handle_data(self, data):
        if self.ld:
            self.schema.append(json.loads(data))
            self.ld = False


def item(guid='a-1', title='題名#1', date='Mon, 02 Nov 2026 00:00:00 GMT', url='https://example.com/a.mp3', text=''):
    return f'<item><title>{title}</title><guid>{guid}</guid><pubDate>{date}</pubDate><enclosure url="{url}"/><description><![CDATA[{text}]]></description></item>'


def feed(*items, name='ブリッジラジオ'):
    return f'<rss><channel><title>{name}</title>{"".join(items)}</channel></rss>'.encode()


class RefreshTest(unittest.TestCase):
    def test_公開済みの回だけを配信IDで取り込む(self):
        got = parse_feed(feed(item(), item(), item('b-2', '総集編〜#1〜19〜'), item('c', date='Tue, 01 Dec 2026 00:00:01 GMT'),
                              item('../x'), item('d', url='javascript:alert(1)'), item('e', url='http://example.com/a.mp3')), NOW)
        self.assertEqual({(x['id'], x['number']) for x in got}, {('a-1', 1), ('b-2', None)})

    def test_説明文はタグと募集欄を除く(self):
        self.assertEqual(plain('<p>A &amp; B</p><script>x()</script><p>C</p>'), 'A & B\nC')
        self.assertEqual(parse_feed(feed(item(text='<p>本文</p><p>▼お便り</p><p>https://example.com</p>')), NOW)[0]['description'], '本文')

    def test_別の番組や空のRSSでは止まる(self):
        for bad in (feed(item(), name='別の番組'), feed(), b'<!DOCTYPE rss><rss/>'):
            with self.assertRaises(ValueError):
                parse_feed(bad, NOW)

    def test_回が急に減ったら上書きしない(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data/episodes.json'
            update([{'id': str(i)} for i in range(20)], path)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                update([{'id': '1'}], path)
            self.assertEqual(path.read_bytes(), before)


class SiteTest(unittest.TestCase):
    def test_公開されるのは決めたファイルだけ(self):
        files = {p.relative_to(DIST).as_posix() for p in DIST.rglob('*') if p.is_file()}
        pages = {f"episodes/{x['id']}/index.html" for x in EPISODES}
        self.assertEqual(files, set(PUBLIC) | pages | {'index.html', '404.html', 'episodes/index.html', 'data/episodes.json', 'sitemap.xml', 'robots.txt'})

    def test_廃止した機能が戻っていない(self):
        self.assertFalse([p for p in ROOT.rglob('*') if p.suffix in ('.mp3', '.zip') and '.git' not in p.parts])
        self.assertFalse(re.findall(r'yu\d\.mp3|new Audio|AudioContext|castVote|総投票数|letterTarget', HOME))
        self.assertNotIn('毎週水曜', HOME)
        self.assertNotIn('25歳', HOME)
        self.assertNotIn('ホストの年齢', HOME)
        self.assertIn('© 2025–2026 BRIDGE RADIO 00S', HOME)
        self.assertEqual(HOME.count('id="letter-to"'), 1)
        self.assertIn('<input type="hidden" id="letter-to" value="みんなへ">', HOME)

    def test_全ページの見出しとリンク(self):
        titles = set()
        for path in DIST.rglob('*.html'):
            with self.subTest(path.relative_to(DIST).as_posix()):
                doc = Doc(path)
                self.assertEqual(doc.h1, 1)
                self.assertEqual(len(doc.ids), len(set(doc.ids)))
                self.assertTrue(doc.meta['description'])
                self.assertEqual(doc.meta['og:image'], BASE + '/share.jpg')
                titles.add(doc.meta['og:url'])
                if path.name == '404.html':
                    self.assertEqual((doc.meta['robots'], doc.canonical), ('noindex', []))
                else:
                    self.assertEqual(doc.canonical, [BASE + '/' + path.relative_to(DIST).as_posix().removesuffix('index.html')])
                    self.assertTrue(doc.schema)
                for link in doc.links:
                    url = urlparse(link)
                    if url.scheme or url.netloc:
                        self.assertEqual(url.scheme, 'https', link)
                    elif url.path:
                        self.assertTrue(url.path.startswith('/'), link)
                        self.assertTrue((DIST / (url.path[1:] + ('index.html' if url.path.endswith('/') else ''))).is_file(), link)
        self.assertEqual(len(titles), len(EPISODES) + 3)

    def test_回のページは正本と一致する(self):
        for ep in EPISODES:
            schema = Doc(DIST / 'episodes' / ep['id'] / 'index.html').schema[0]
            self.assertEqual((schema['@type'], schema['identifier'], schema['name'], schema['datePublished']), ('PodcastEpisode', ep['id'], ep['title'], ep['publishedAt']))
            self.assertEqual(schema['associatedMedia']['contentUrl'], ep['audioUrl'])

    def test_サイトマップは公開ページと一致する(self):
        found = [x.text for x in ET.parse(DIST / 'sitemap.xml').iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        pages = [BASE + '/' + p.relative_to(DIST).as_posix().removesuffix('index.html') for p in DIST.rglob('index.html')]
        self.assertEqual(sorted(found), sorted(pages))

    def test_公開データに決めた項目以外を入れない(self):
        data = json.loads((DIST / 'data/episodes.json').read_text(encoding='utf-8'))
        self.assertEqual((data['schemaVersion'], data['visibility'], len(data['episodes'])), (1, 'public', len(EPISODES)))
        for ep in data['episodes']:
            self.assertEqual(set(ep), {'id', 'number', 'title', 'publishedAt', 'durationSeconds', 'url'})

    def test_鍵や内部の置き場所が混ざっていない(self):
        secret = re.compile(r'AIza[0-9A-Za-z_-]{30}|sk-[0-9A-Za-z-]{20}|gh[pousr]_[0-9A-Za-z]{30}|BEGIN [A-Z ]*PRIVATE KEY|drive\.google\.com|[\w.+-]+@gmail\.com')
        for path in ROOT.rglob('*'):
            if path.is_file() and '.git' not in path.parts and path.suffix in ('.html', '.js', '.mjs', '.json', '.css', '.py', '.md', '.toml', '.xml', '.txt', '.yml') and path != Path(__file__).resolve():
                self.assertIsNone(secret.search(path.read_text(encoding='utf-8')), str(path.relative_to(ROOT)))


if __name__ == '__main__':
    unittest.main()
