"""公開するファイルだけを dist/ に作る。外部の部品も通信も使わない。

使い方: python3 scripts/build.py
"""
from datetime import datetime, timedelta, timezone
from html import escape as e
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
BASE = 'https://spectacular-cuchufli-3e84ee.netlify.app'
RSS = 'https://anchor.fm/s/10b7b57e4/podcast/rss'
SPOTIFY = 'https://open.spotify.com/show/7CS0NT2megKVd6CCC1V2EF'
APPLE = 'https://podcasts.apple.com/jp/podcast/id1864707587'
# ここに書いたものだけが公開される
PUBLIC = ['sw.js', 'manifest.json', 'favicon.ico', 'icon-192.png', 'icon-512.png', 'ogp.png',
          'logo.webp', 'share.jpg', 'assets/pages.css', 'assets/search.js']
SHOW = {
    '@type': 'PodcastSeries', '@id': BASE + '/#podcast', 'name': 'ブリッジラジオ 00s', 'url': BASE + '/',
    'webFeed': RSS, 'image': BASE + '/icon-512.png', 'inLanguage': 'ja',
    'description': '2000年代生まれの仲間たちが、日常の「違和感」や「愛おしさ」を言葉にする雑談ポッドキャスト。',
    'sameAs': [SPOTIFY, APPLE, 'https://www.youtube.com/@ブリッジラジオ', 'https://www.instagram.com/bridge_radio',
               'https://x.com/bridge_radio00s', 'https://www.tiktok.com/@bridgeradio2000'],
}


def path_of(ep):
    return f"/episodes/{ep['id']}/"


def day(ep):
    at = datetime.strptime(ep['publishedAt'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return (at + timedelta(hours=9)).strftime('%Y.%m.%d')


def meta(ep):
    minutes = round(ep['durationSeconds'] / 60)
    return day(ep) + (f' · {minutes} MIN' if minutes else '')


def excerpt(ep, limit):
    lines = [x for x in ep['description'].split('\n') if not x.startswith(('出演:', '出演：'))]
    text = ' '.join(lines)
    return text[:limit] + '…' if len(text) > limit else text


def json_ld(value):
    return '<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', **value}, ensure_ascii=False).replace('<', '\\u003c') + '</script>'


def analytics(home):
    start = home.index('<!-- Google Analytics -->')
    return home[start:home.index('<!-- Google Search Console -->', start)].strip()


def page(home, path, title, description, body, schema=None, head='', index=True):
    title += '｜ブリッジラジオ 00s'
    url = BASE + path
    robots = f'<link rel="canonical" href="{url}">' if index else '<meta name="robots" content="noindex">'
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{e(title)}</title>
{analytics(home)}
<meta name="description" content="{e(description)}">
{robots}
<meta property="og:type" content="website">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="ブリッジラジオ 00s">
<meta property="og:locale" content="ja_JP">
<meta property="og:image" content="{BASE}/share.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FFD600">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/icon-192.png">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Rounded+Mplus+1c:wght@500;700;800;900&display=swap">
<link rel="stylesheet" href="/assets/pages.css">
{json_ld(schema) if schema else ''}{head}
</head>
<body>
<header class="topbar"><a href="/">BRIDGE RADIO 00s</a></header>
<main>
{body}
</main>
<nav class="nav" aria-label="メニュー">
<a href="/"><span aria-hidden="true">🏠</span>ホーム</a>
<a href="/#cast"><span aria-hidden="true">🎤</span>キャスト</a>
<a href="/#blog"><span aria-hidden="true">📝</span>ブログ</a>
<a href="/#fan"><span aria-hidden="true">💌</span>参加</a>
</nav>
</body>
</html>
'''


def row(ep, searchable=False):
    search = f' data-search="{e(ep["title"] + " " + ep["description"])}"' if searchable else ''
    return f'<a class="ep-item" href="{path_of(ep)}"{search}><span class="ep-title">{e(ep["title"])}</span><span class="ep-meta">{meta(ep)}</span></a>'


def home_page(home, episodes):
    def fill(source, name, content):
        start, end = f'<!-- {name}:START -->', f'<!-- {name}:END -->'
        if source.count(start) != 1 or source.count(end) != 1:
            raise ValueError(f'index.html に {name} の目印がない')
        return source[:source.index(start)] + content + source[source.index(end) + len(end):]
    latest = '\n'.join(
        f'''<a class="ep-item" href="{path_of(ep)}" data-id="{e(ep['id'])}"><div class="ep-info"><div class="ep-title">{e(ep['title'])}</div><div class="ep-meta">{meta(ep)}</div></div><div class="ep-play">▶</div></a>'''
        for ep in episodes[:6])
    return fill(fill(home, 'EPISODES', latest), 'SCHEMA', json_ld(SHOW))


def episode_page(home, ep, newer, older):
    around = ''.join(f'<h2>{label}</h2>{row(x)}' for label, x in (('次の回', newer), ('前の回', older)) if x)
    source = f'<a class="btn-sub" href="{e(ep["sourceUrl"])}" target="_blank" rel="noopener">配信ページで聴く</a>' if ep['sourceUrl'] else ''
    body = f'''<p class="crumb"><a href="/episodes/">← 過去回を探す</a></p>
<article>
<p class="ep-meta">{meta(ep)}</p>
<h1>{e(ep['title'])}</h1>
<audio controls preload="none" src="{e(ep['audioUrl'])}" aria-label="{e(ep['title'])}"></audio>
<p class="description">{e(ep['description'])}</p>
<div class="actions">
<a class="btn-main" href="{SPOTIFY}" target="_blank" rel="noopener">🎵　Spotifyで番組を開く</a>
{source}
<a class="btn-sub" href="/#fan">📮　番組にお便りを送る</a>
</div>
</article>
<section class="around">{around}</section>'''
    url = BASE + path_of(ep)
    schema = {'@type': 'PodcastEpisode', '@id': url, 'url': url, 'identifier': ep['id'], 'name': ep['title'],
              'description': excerpt(ep, 500) or ep['title'], 'datePublished': ep['publishedAt'], 'inLanguage': 'ja', 'image': BASE + '/icon-512.png',
              'associatedMedia': {'@type': 'MediaObject', 'contentUrl': ep['audioUrl']},
              'partOfSeries': {'@type': 'PodcastSeries', '@id': SHOW['@id'], 'name': SHOW['name'], 'url': SHOW['url']}}
    if ep['number'] is not None:
        schema['episodeNumber'] = ep['number']
    if ep['durationSeconds']:
        schema['timeRequired'] = f"PT{ep['durationSeconds']}S"
    return page(home, path_of(ep), ep['title'], excerpt(ep, 110) or ep['title'], body, schema)


def list_page(home, episodes):
    body = f'''<h1>過去回を探す</h1>
<p class="lead">全{len(episodes)}回。気になる言葉、メンバーの名前、回の番号で探せます。</p>
<label class="search" for="q">キーワード<input type="search" id="q" placeholder="例：旅行　たそ　94" autocomplete="off" enterkeyhint="search"></label>
<p class="count" id="count" role="status">{len(episodes)}件</p>
<div class="ep-list" id="list">
{chr(10).join(row(ep, True) for ep in episodes)}
</div>
<p class="empty" id="empty" hidden>見つかりませんでした。別の言葉で探してみてください。</p>'''
    return page(home, '/episodes/', '過去回を探す', f'ブリッジラジオ 00s の過去回 全{len(episodes)}回を、言葉・メンバー・番号で探せます。', body,
                {'@type': 'CollectionPage', 'name': 'ブリッジラジオ 00s 過去回一覧', 'url': BASE + '/episodes/', 'inLanguage': 'ja', 'about': {'@id': SHOW['@id'], '@type': 'PodcastSeries', 'name': SHOW['name']}},
                '<script defer src="/assets/search.js"></script>')


def write(path, text):
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='utf-8')


def build():
    home = (ROOT / 'index.html').read_text(encoding='utf-8')
    episodes = json.loads((ROOT / 'data/episodes.json').read_text(encoding='utf-8'))['episodes']
    if not episodes or len({x['id'] for x in episodes}) != len(episodes):
        raise ValueError('回のデータが空か、IDが重複している')
    shutil.rmtree(OUT, ignore_errors=True)
    for name in PUBLIC:
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, OUT / name)
    write('index.html', home_page(home, episodes))
    write('episodes/index.html', list_page(home, episodes))
    for i, ep in enumerate(episodes):
        write(path_of(ep).strip('/') + '/index.html', episode_page(home, ep, episodes[i - 1] if i else None, episodes[i + 1] if i + 1 < len(episodes) else None))
    write('404.html', page(home, '/404.html', 'ページが見つかりません', 'ページが見つかりません。',
                           '<h1>ページが見つかりません</h1><p class="lead">移動したか、なくなったページです。</p><div class="actions"><a class="btn-main" href="/episodes/">過去回を探す</a><a class="btn-sub" href="/">ホームへ</a></div>', index=False))
    # 他のアプリが読むための公開データ。内部の情報は入れない
    write('data/episodes.json', json.dumps({'schemaVersion': 1, 'visibility': 'public', 'source': RSS, 'episodes': [
        {k: ep[k] for k in ('id', 'number', 'title', 'publishedAt', 'durationSeconds')} | {'url': BASE + path_of(ep)} for ep in episodes]}, ensure_ascii=False, separators=(',', ':')) + '\n')
    urls = [('/', episodes[0]), ('/episodes/', episodes[0])] + [(path_of(ep), ep) for ep in episodes]
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(
        f"<url><loc>{BASE}{path}</loc><lastmod>{ep['publishedAt'][:10]}</lastmod></url>\n" for path, ep in urls) + '</urlset>\n')
    write('robots.txt', f'User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n')
    print(f'{len(episodes)}回分のページを dist/ に作成')


if __name__ == '__main__':
    build()
