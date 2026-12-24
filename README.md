# ブリッジラジオ 00s 公式サイト

外部の部品を使わない静的サイトです。公開されるのは `scripts/build.py` が作る `dist/` の中だけです。

| 場所 | 内容 |
|---|---|
| `index.html` | ホーム・キャスト・ブログ・参加の画面 |
| `sw.js` | 圏外でもホームを開くための保存 |
| `data/episodes.json` | 番組の公開RSSから作った過去回データ |
| `scripts/refresh.py` | 過去回データの更新 |
| `scripts/build.py` | 公開ファイルの作成（個別ページ、検索、サイトマップ） |
| `tests/` | 自動試験 |

## 新しい回を反映する

```sh
python3 scripts/refresh.py   # 公開RSSから更新
python3 scripts/build.py     # dist/ を作成
```

ホームの最新回は閲覧時にも確認するため、更新前でも新しい回は表示されます。

## 試験

```sh
python3 scripts/build.py
python3 -m unittest discover -s tests
node tests/browser.mjs       # playwright が必要。外部には接続しない
```

## 決まりごと

- お便りの宛先は、Googleフォームの選択肢「みんなへ」と完全に一致させる
- 回のIDは配信元の `guid` を使う。番号のない回があるため、番号は鍵にしない
- 確かめられない数字（再生数・投票数など）を表示しない
- 公開するファイルを増やすときは `scripts/build.py` の `PUBLIC` に書く
- 画面の保存方法を変えたら `sw.js` の `CACHE_NAME` を上げる
