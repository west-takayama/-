// 過去回・下書き・ページ内リンクの試験（browser.mjs から呼ばれる）
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import path from 'node:path';

export default ({ open, text, root }) => {
  const published = async () => JSON.parse(await readFile(path.join(root, 'data/episodes.json'), 'utf8')).episodes;
  return {
    async '過去回を言葉・複数語・番号で探せる'() {
      const all = await published();
      const page = await open({ at: 'episodes/' });
      const shown = () => page.locator('#list .ep-item:visible');
      assert.equal(await shown().count(), all.length);
      const numbered = all.find(e => e.number === 94);
      for (const word of ['94', '#94', '＃９４']) {
        await page.fill('#q', word);
        assert.equal(await shown().first().getAttribute('href'), `/episodes/${numbered.id}/`, word);
        assert.equal(await shown().count(), 1, word);
      }
      await page.fill('#q', 'たそ');
      const one = await shown().count();
      await page.fill('#q', 'タソ　いが');
      const two = await shown().count();
      assert.ok(one > two && two > 0, `${one} > ${two}`);
      await page.fill('#q', '該当なしの言葉');
      assert.equal(await text(page, 'count'), '0件');
      assert.ok(await page.locator('#empty').isVisible());
      await page.fill('#q', '');
      assert.equal(await shown().count(), all.length);
      assert.deepEqual(page.errors, []);
    },
    async '最新回は通信できなくても出て、個別ページへ移れる'() {
      const [latest] = await published();
      const page = await open();
      const first = page.locator('#ep-list .ep-item').first();
      assert.equal(await page.locator('#ep-list .ep-item').count(), 6);
      assert.equal(await first.getAttribute('href'), `/episodes/${latest.id}/`);
      await first.click();
      await page.waitForURL('**/episodes/**');
      assert.equal(await page.locator('h1').innerText(), latest.title);
      assert.equal(await page.locator('audio').getAttribute('preload'), 'none');
      await page.click('text=番組にお便りを送る');
      await page.waitForSelector('#page-fan.active');
      assert.deepEqual(page.errors, []);
    },
    async '新しい回があれば差し替え、既存の回は個別ページへつなぐ'() {
      const [latest] = await published();
      const ep = (guid, name) => ({ kind: 'podcast-episode', episodeGuid: guid, trackName: name, trackViewUrl: 'https://podcasts.apple.com/x', releaseDate: '2026-12-31T15:00:00Z', trackTimeMillis: 1800000 });
      const page = await open({ data: { 'itunes.apple.com': JSON.stringify({ results: [ep('new', '新しい回'), ep(latest.id, '既存の回')] }) } });
      await page.waitForSelector('#ep-list >> text=新しい回');
      const links = await page.locator('#ep-list .ep-item').evaluateAll(a => a.map(x => x.getAttribute('href')));
      assert.deepEqual(links, ['https://podcasts.apple.com/x', `/episodes/${latest.id}/`]);
      assert.match(await text(page, 'ep-list'), /2027\.01\.01 · 30 MIN/);
    },
    async '下書きは戻り、消せて、24時間で消える'() {
      const page = await open({ at: '#fan' });
      assert.equal(await page.locator('#letter-clear').isVisible(), false);
      await page.fill('#letter-name', '名前');
      await page.fill('#letter-body', '下書き<b>');
      await page.selectOption('#letter-public', 'いいえ');
      await page.reload();
      assert.deepEqual(await page.evaluate(() => ['letter-name', 'letter-body', 'letter-public', 'letter-to'].map(i => document.getElementById(i).value)), ['名前', '下書き<b>', 'いいえ', 'みんなへ']);
      assert.equal(await text(page, 'letter-count'), '6');
      assert.equal(await page.evaluate(() => localStorage.length), 0);
      await page.evaluate(() => { const d = JSON.parse(sessionStorage['bridge-letter-draft']); d.at -= 86400001; sessionStorage['bridge-letter-draft'] = JSON.stringify(d); });
      await page.reload();
      assert.equal(await page.inputValue('#letter-body'), '');
      assert.equal(await page.evaluate(() => sessionStorage.length), 0);
      await page.fill('#letter-body', 'もう一度');
      await page.click('#letter-clear');
      await page.reload();
      assert.equal(await page.inputValue('#letter-body'), '');
      await page.evaluate(() => sessionStorage.setItem('bridge-letter-draft', '{"at":9e15,"values":null}'));
      await page.reload();
      assert.deepEqual(page.errors, []);
    },
    async '過去回のページも横はみ出し・小さいボタンがない'() {
      const all = await published();
      const longest = all.reduce((a, b) => (b.title.length > a.title.length ? b : a));
      await Promise.all([320, 390, 430, 768, 1280].map(async width => {
        const page = await open({ viewport: { width, height: 844 }, at: 'episodes/' });
        for (const at of ['episodes/', `episodes/${longest.id}/`, `episodes/${all.at(-1).id}/`, '404.html']) {
          await page.goto(new URL('/' + at, page.url()).href);
          const r = await page.evaluate(() => ({
            over: document.documentElement.scrollWidth - innerWidth,
            small: [...document.querySelectorAll('a, button, input')].filter(e => { const b = e.getBoundingClientRect(); return b.height < 44 || b.width < 44; }).map(e => e.outerHTML.slice(0, 80)),
          }));
          assert.deepEqual(r, { over: 0, small: [] }, `${width}px ${at}`);
        }
      }));
    },
  };
};
