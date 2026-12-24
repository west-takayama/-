// 画面の試験。外部サイトには接続せず、すべて模擬データで確かめる。お便りは送信しない。
// 使い方: node tests/browser.mjs [公開フォルダ]   （playwright が必要）
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { cp, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import path from 'node:path';
import assert from 'node:assert/strict';

const require = createRequire(import.meta.url);
let playwright;
try { playwright = require('playwright'); } catch {
  playwright = require(path.join(execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim(), 'playwright'));
}
const root = path.resolve(process.argv[2] || 'dist');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.xml': 'application/xml', '.txt': 'text/plain' };

function serve(dir) {
  const server = createServer(async (req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (p.endsWith('/')) p += 'index.html';
    const file = path.join(dir, path.normalize(p));
    try {
      const body = await readFile(file);
      res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream', 'cache-control': 'public,max-age=0,must-revalidate' });
      res.end(body);
    } catch { res.writeHead(404); res.end('not found'); }
  });
  return new Promise(ok => server.listen(0, '127.0.0.1', () => ok({ server, url: `http://127.0.0.1:${server.address().port}/` })));
}

const browser = await playwright.chromium.launch();
const { server, url } = await serve(root);
const GOAL = '1vRsglf4PxOpvzroovCmZGgGQLpUMGd3PEnqqempngNT5zBqPajYbXwoRYVf7r', NEWS = '1vTum36lyYWNpzOeKuPD5ZZPVEyg0GufJJYuKmvH1c';

async function open({ data = {}, viewport = { width: 390, height: 844 }, at = '', ...options } = {}) {
  const context = await browser.newContext({ viewport, isMobile: viewport.width < 700, hasTouch: viewport.width < 700, serviceWorkers: 'block', ...options });
  await context.route(u => !u.href.startsWith(url), route => {
    const u = route.request().url();
    const hit = Object.entries(data).find(([key]) => u.includes(key));
    return hit ? route.fulfill({ status: 200, contentType: 'text/plain; charset=utf-8', headers: { 'access-control-allow-origin': '*' }, body: hit[1] }) : route.abort();
  });
  const page = await context.newPage();
  page.errors = [];
  page.on('pageerror', e => page.errors.push(e.message));
  await page.goto(url + at);
  return page;
}
const text = (page, id) => page.locator('#' + id).innerText();
const settled = (page, id) => page.waitForFunction(i => !document.getElementById(i).textContent.includes('読み込み中'), id);

const tests = {
  async 'お便りはどの入口からも「みんなへ」宛になる'() {
    const page = await open();
    await page.evaluate(() => { window.opened = []; window.open = u => { window.opened.push(u); }; });
    const ids = await page.evaluate(() => Object.keys(profiles));
    assert.equal(ids.length, 13);
    for (const id of [null, ...ids]) {
      if (id) {
        await page.evaluate(i => { switchPageById('cast'); openProfile(i); }, id);
        await page.click('#profileLetterBtn');
        await page.waitForSelector('#page-fan.active');
      } else await page.click('.nav-btn:has-text("参加")');
      await page.fill('#letter-body', '試験 & 本文');
      await page.click('#fan-letter .btn-main');
      const sent = new URL(await page.evaluate(() => window.opened.pop()));
      assert.equal(sent.host, 'docs.google.com');
      assert.equal(sent.searchParams.get('entry.2111815986'), 'みんなへ', String(id));
      assert.equal(sent.searchParams.get('entry.721706859'), '試験 & 本文');
      assert.equal(sent.searchParams.get('entry.1377887326'), 'はい');
    }
    assert.deepEqual(page.errors, []);
  },
  async '空のお便りではフォームを開かない'() {
    const page = await open();
    await page.evaluate(() => { window.opened = 0; window.open = () => { window.opened++; }; switchPageById('fan'); });
    await page.click('#fan-letter .btn-main');
    assert.equal(await page.evaluate(() => window.opened), 0);
  },
  async '外部データが全部止まっても、仮の数字を出さない'() {
    const page = await open();
    for (const id of ['goal-updated', 'news-list', 'blog-list', 'ep-list']) await settled(page, id);
    assert.equal(await text(page, 'goal-updated'), '読み込めませんでした');
    assert.equal(await text(page, 'goal-count'), '－');
    assert.match(await text(page, 'news-list'), /読み込めませんでした/);
    assert.deepEqual(page.errors, []);
  },
  async '目標の数字は正しい形式のときだけ出す'() {
    for (const bad of ['<!DOCTYPE html><p>1,2</p>', '現在,目標,更新\nabc,10000,2026/12/1', '現在,目標,更新\n10,0,2026/12/1', '見出しだけ']) {
      const page = await open({ data: { [GOAL]: bad } });
      await settled(page, 'goal-updated');
      assert.equal(await text(page, 'goal-count'), '－', bad);
      await page.context().close();
    }
    const old = await open({ data: { [GOAL]: '現在の再生数,目標,最終更新\n"4,800","10,000",2026.5/29 21:25' }, reducedMotion: 'reduce' });
    await settled(old, 'goal-updated');
    assert.match(await text(old, 'goal-count'), /^4,800\s*\/ 10,000$/);
    assert.equal(await text(old, 'goal-updated'), '2026.5/29 21:25 時点の記録です');
    const near = await open({ data: { [GOAL]: '現在の再生数,目標,最終更新\n9960,10000,' }, reducedMotion: 'reduce' });
    await settled(near, 'goal-updated');
    assert.equal(await text(near, 'goal-pct'), '99%');
    assert.equal(await near.locator('#goal-complete').isVisible(), false, '未達成で祝わない');
  },
  async '外部の文字列はHTMLとして動かない'() {
    const evil = '<img src=x onerror=window.hacked=1>';
    const page = await open({ data: {
      [NEWS]: `日付,題名,URL\n2026.12.1,"${evil},続き",javascript:alert(1)\n2026.12.2,正常,https://example.com/a`,
      'itunes.apple.com': JSON.stringify({ results: [{ kind: 'podcast-episode', trackName: evil, trackViewUrl: 'https://podcasts.apple.com/x', releaseDate: '2026-12-01T00:00:00Z', trackTimeMillis: 60000 }] }),
      'rss2json': JSON.stringify({ items: [{ title: evil, link: 'https://note.com/x', pubDate: '2026-12-01 00:00:00', description: `<p>本文${evil}</p>` }] }),
    } });
    for (const id of ['news-list', 'ep-list', 'blog-list']) await settled(page, id);
    await page.waitForTimeout(200);
    assert.equal(await page.evaluate(() => window.hacked), undefined);
    assert.equal(await page.locator('#news-list a').count(), 1);
    assert.match(await page.locator('#news-list').innerText(), /続き/);
    assert.match(await page.locator('#blog-list').innerText(), /2026\.12\.01/);
  },
  async '投票と占い音声は無く、占いは1日3回で動く'() {
    const page = await open();
    assert.equal(await page.locator('[id*=vote], [class*=vote], audio#yu').count(), 0);
    assert.equal(await page.evaluate(() => typeof castVote), 'undefined');
    for (let i = 0; i < 3; i++) {
      await page.evaluate(first => first ? revealFortune() : drawAgain(), i === 0);
      await page.waitForFunction(() => document.getElementById('horoscope-result-state').style.display === 'block');
    }
    assert.match(await text(page, 'horoscope-result-next'), /今日の占いは終了/);
    assert.deepEqual(page.errors, []);
  },
  async 'プロフィールはキーボードで開閉できる'() {
    const page = await open({ viewport: { width: 1280, height: 800 } });
    await page.evaluate(() => switchPageById('cast'));
    await page.locator('.cast-card2:has-text("むさし")').focus();
    await page.keyboard.press('Enter');
    assert.equal(await text(page, 'profileName'), 'むさし');
    assert.equal(await text(page, 'profileIcon'), '🦥');
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#profileModal.open').count(), 0);
    assert.equal(await page.evaluate(() => document.activeElement.className), 'cast-card2');
  },
  async 'キャスト13人の絵と名前が、一覧・紹介・ホームで一致する'() {
    const page = await open();
    const r = await page.evaluate(() => Object.entries(profiles).map(([id, p]) => {
      switchPageById('cast');
      openProfile(id);
      const quote = document.getElementById('profileQuote');
      const out = [p.icon + p.name, document.querySelector(`.cast-card2[onclick*="'${id}'"]`).querySelector('.cast-card2-icon').textContent + document.querySelector(`.cast-card2[onclick*="'${id}'"] .cast-card2-name`).textContent, quote.offsetHeight > 0 === !!p.quote];
      closeProfile();
      return out;
    }));
    const chips = await page.locator('#page-home .member-chip').evaluateAll(a => a.map(x => x.textContent));
    assert.deepEqual(chips, r.map(x => x[0]));
    for (const [data, card, quote] of r) { assert.equal(card, data); assert.ok(quote, data); }
    assert.ok(chips.includes('🦚りゅう') && chips.includes('🐆りゅーや'));
  },
  async '横はみ出し・小さいボタン・入力時の拡大がない'() {
    await Promise.all([320, 375, 390, 430, 768, 1280].map(async width => {
      const page = await open({ viewport: { width, height: 844 } });
      for (const id of ['home', 'cast', 'blog', 'fan']) {
        const r = await page.evaluate(i => {
          switchPageById(i);
          const shown = [...document.querySelectorAll('.page.active :is(a,button,select,input:not([type=hidden]),textarea), .nav button')].map(e => [e, e.getBoundingClientRect()]).filter(([, b]) => b.width);
          return {
            over: document.documentElement.scrollWidth - innerWidth,
            small: shown.filter(([, b]) => b.height < 44 || b.width < 44).map(([e]) => e.className),
            zoom: shown.filter(([e]) => e.matches('input,select,textarea') && parseFloat(getComputedStyle(e).fontSize) < 16).map(([e]) => e.id),
          };
        }, id);
        assert.deepEqual(r, { over: 0, small: [], zoom: [] }, `${width}px ${id}`);
      }
    }));
  },
  async '更新はすぐ届き、圏外でも開ける（旧版からの更新を含む）'() {
    const dir = await mkdtemp(path.join(tmpdir(), 'br-'));
    const site = await serve(dir);
    try {
      await cp(root, dir, { recursive: true });
      const html = await readFile(path.join(dir, 'index.html'), 'utf8');
      const oldSw = `self.addEventListener('install',e=>e.waitUntil(caches.open('bridge-radio-v2').then(c=>c.addAll(['/','/index.html']))));
        self.addEventListener('fetch',e=>e.respondWith(caches.match(e.request).then(c=>c||fetch(e.request))));`;
      const newSw = await readFile(path.join(dir, 'sw.js'), 'utf8');
      const put = (name, sw) => Promise.all([writeFile(path.join(dir, 'index.html'), html.replace(/<title>/, `<title>${name} `)), writeFile(path.join(dir, 'sw.js'), sw)]);
      const context = await browser.newContext();
      await context.route(u => !u.href.startsWith(site.url), r => r.abort());
      const page = await context.newPage();
      const visit = async () => { await page.goto(site.url); await page.waitForTimeout(500); return (await page.title()).split(' ')[0]; };
      await put('OLD', oldSw);
      await visit(); await page.evaluate(() => navigator.serviceWorker.ready); await visit();
      await put('NEW1', newSw);
      await visit(); // 旧版が最後に一度だけ出る。裏で新版に入れ替わる
      const start = Date.now();
      while (String(await page.evaluate(() => caches.keys())) !== 'bridge-radio-v3') {
        assert.ok(Date.now() - start < 10000, '新版に入れ替わらない');
        await page.waitForTimeout(100);
      }
      console.log(`    旧版からの入れ替わり: ${Date.now() - start + 500}ミリ秒以内`);
      assert.equal(await visit(), 'NEW1');
      await put('NEW2', newSw);
      assert.equal(await visit(), 'NEW2');
      assert.deepEqual(await page.evaluate(() => caches.keys()), ['bridge-radio-v3']);
      await context.setOffline(true);
      assert.equal(await visit(), 'NEW2');
      assert.equal(await page.evaluate(() => fetch('https://example.com/x').then(() => 'ok', () => 'failed')), 'failed');
    } finally { site.server.close(); await rm(dir, { recursive: true, force: true }); }
  },
};
const more = path.join(import.meta.dirname, 'browser-episodes.mjs');
if (existsSync(more) && existsSync(path.join(root, 'episodes'))) Object.assign(tests, (await import(more)).default({ open, text, settled, root }));

const results = await Promise.all(Object.entries(tests).map(([name, run]) => run().then(() => [name], error => [name, error])));
for (const [name, error] of results) console.log(error ? `NG  ${name}\n${error.stack}` : `OK  ${name}`);
await browser.close(); server.close();
const failed = results.filter(r => r[1]).length;
console.log(`${results.length - failed}/${results.length} 合格`);
process.exit(failed ? 1 : 0);
