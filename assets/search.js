// 過去回の検索。入力内容はどこにも送らない。
(() => {
  const input = document.getElementById('q');
  const normalize = s => s.normalize('NFKC').toLowerCase().replace(/[\u30a1-\u30f6]/g, c => String.fromCharCode(c.charCodeAt(0) - 0x60));
  const rows = [...document.querySelectorAll('#list .ep-item')].map(el => [el, normalize(el.dataset.search)]);
  function update() {
    const words = normalize(input.value).split(/\s+/).filter(Boolean);
    let count = 0;
    for (const [el, text] of rows) {
      // 数字だけの言葉は、回の番号と一致するものを探す
      const hit = words.every(w => /^#?\d+$/.test(w) ? new RegExp(`#\\s*${w.replace('#', '')}(?!\\d)`).test(text) : text.includes(w));
      el.hidden = !hit;
      count += hit;
    }
    document.getElementById('count').textContent = `${count}件`;
    document.getElementById('empty').hidden = count > 0;
  }
  input.addEventListener('input', update);
  if (input.value) update(); // 「戻る」で言葉が残っているとき
  addEventListener('pageshow', update);
})();
