# 公式サイト

地方公共団体と国の機関の公式サイトの URL を持つデータセットです。毎月サイトを開いて、ページのタイトルに団体・機関の名前を含むことを確認し、その記録を残します。法人番号と全国地方公共団体コードで、ほかのデータセットと結合できます。

## テーブル

| テーブル | 内容 |
| --- | --- |
| `websites.official_sites` | 今の公式サイトの URL。1 行が 1 つの団体・機関。毎月の確認で上書きする |
| `websites.official_site_events` | URL の変更と、人の記録。1 行が 1 回の変更か記録 |

対象は次のとおりです。

- 地方公共団体: 「統計に用いる標準地域コード」（総務省統計局）の都道府県・市区町村・政令指定都市の区。郡・支庁と、役場の無い北方領土の 6 村は含めません
- 国の機関: 「法人番号公表サイト」（国税庁）の法人種別 101（国の機関）。府省庁・委員会・本部など、裁判所、検察庁です。簡易裁判所（東京簡易裁判所を除く）と検察審査会は地方裁判所のサイトの中にあるので含めません

`website_url` には、確認できていない候補の URL も入ります。確認できた URL だけを使うときは `verified_at IS NOT NULL` で絞り込みます。

## 使い方

茨城県の市町村の公式サイトを、確認した日と並べる:

```sql
SELECT local_government_code, name, website_url, verified_at
FROM official_sites.websites.official_sites
WHERE prefecture = '茨城県' AND organization_type = 'municipality'
ORDER BY local_government_code;
```

確認できていない団体・機関を、最後に開いた結果と並べる:

```sql
SELECT name, website_url, verified_at, last_http_status, last_page_title
FROM official_sites.websites.official_sites
WHERE verified_at IS NULL OR verified_at < last_checked_at;
```

## 作り方

毎月の巡回（`main.py`）は、公開中のバージョンの `official_sites` と `official_site_events` を読み、次のように進みます。

1. 対象の団体・機関を、標準地域コード（`soumu`）と法人番号（`houjin_bangou`）から作る。人が最後に対象から外した団体・機関は除く
2. 開く URL を決める。人が最後に記録した URL があればその URL、なければ確認できた今の URL。確認できた URL が無い団体・機関は、候補の URL をすべて開く
3. HTTP 200 でページのタイトルに名前を含めば、確認できたとする。人が記録した URL は、HTTP 200 で開ければ確認できたとする
4. 確認できた URL が無く、候補のサイトが接続を拒否した（HTTP 401・403）ときは、その候補の URL を未確認（`verified_at` が NULL）で入れる
5. `official_sites` を上書きする。確認できた到達先の URL が今の URL と違えば、`official_site_events` に 1 行追記する

名前の照合では、名前のほかに「市」「町」などを除いた語幹（2 文字以上）と、よみがなの語幹（3 文字以上）も使います。「ヶ・ケ」「檮・梼」は同じ文字として扱います。政令指定都市の区は、ほかの団体と重なりやすいので名前だけで照合します。

URL の候補は次の一覧から取ります。

- 地方公共団体と府省庁・委員会・本部など: Wikidata の公式サイト（P856）を、全国地方公共団体コード（P429）か法人番号（P3225）で引いたもの
- 裁判所: 裁判所ウェブサイトの「各地の裁判所」
- 検察庁: 検察庁ウェブサイトの「各検察庁の紹介」

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
