"""公式サイトを持たせる対象と、URL の候補。

対象:
- 地方公共団体: 標準地域コード (soumu) の都道府県・市区町村・政令指定都市の区。郡・支庁と、役場の無い北方領土の 6 村は含めない。
  法人番号は houjin_bangou の法人種別 201 を都道府県名と団体名で突き合わせて付ける
- 国の機関: houjin_bangou の法人種別 101。簡易裁判所（東京簡易裁判所を除く）と検察審査会は、
  地方裁判所のサイトの中にあるので含めない

URL の候補 (一覧に無い対象にだけ探す):
- 地方公共団体と府省庁・委員会・本部など: Wikidata の公式サイト (P856) を全国地方公共団体コード (P429) か法人番号 (P3225) で引く
- 裁判所: 裁判所ウェブサイトの「各地の裁判所」。地方裁判所と家庭裁判所は同じサイト
- 検察庁: 検察庁ウェブサイトの「各検察庁の紹介」
"""

import csv
import io
import re
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

from pipelines.sites import USER_AGENT

LOCAL = """
with m as (
    select
        area_code || cast((11 - (6 * cast(area_code[1] as int) + 5 * cast(area_code[2] as int)
            + 4 * cast(area_code[3] as int) + 3 * cast(area_code[4] as int)
            + 2 * cast(area_code[5] as int)) % 11) % 10 as varchar) as local_government_code,
        prefecture,
        name_kana as yomigana,
        case
            when is_prefecture then prefecture
            when area_kind = 'designated_city' then designated_city
            else city_and_county
        end as name,
        case
            when area_kind = 'municipality' and prefecture = '東京都' and city_and_county like '%区'
                then 'special_ward'
            else area_kind
        end as organization_type
    from soumu.code.municipalities
    where area_kind in ('prefecture', 'municipality', 'designated_city', 'ward')
        -- 北方領土の 6 村は役場が無い
        and area_code not between '01695' and '01700'
)
select coalesce(h.legal_entity_number, '') as legal_entity_number, m.*
from m
left join houjin_bangou.legal_entities.legal_entity_numbers h
    -- 表記は「ヶ・ケ」「檮・梼」が揺れる
    on not h.is_closed and h.kind = '201' and h.prefecture = m.prefecture
    and translate(h.name, 'ケ檮', 'ヶ梼') = translate(m.name, 'ケ檮', 'ヶ梼')
    and m.organization_type <> 'ward'
-- 同じ名前の団体が同じ都道府県に複数あれば、所在地が自分の団体を選ぶ
-- (法人番号の所在地は、市町村なら自分、政令指定都市なら市役所のある区、都道府県なら県庁所在地)
qualify row_number() over (partition by m.local_government_code order by h.local_government_code = m.local_government_code desc nulls last) = 1
"""

NATIONAL = """
select
    legal_entity_number,
    '' as local_government_code,
    prefecture,
    '' as yomigana,
    name,
    case
        when name like '%裁判所' then 'court'
        when name like '%検察庁' then 'public_prosecutors_office'
        else 'national_agency'
    end as organization_type
from houjin_bangou.legal_entities.legal_entity_numbers
where not is_closed and kind = '101'
    and not (name like '%簡易裁判所' and name <> '東京簡易裁判所')
    and name not like '%検察審査会'
"""

COURTS = "https://www.courts.go.jp/courthouse/map/index.html"
PROSECUTORS = "https://www.kensatsu.go.jp/kakuchou/index.htm"
SUPREME_COURT = {"最高裁判所": "https://www.courts.go.jp/saikosai/index.html"}
ANCHOR = re.compile(r'href="([^"]+)"[^>]*>([^<]+)<')

WIKIDATA = """
SELECT ?key ?url WHERE {
  VALUES ?key { %s }
  ?item wdt:%s ?key ; wdt:P856 ?url .
}
"""


def organizations(con) -> list[dict]:
    """con には soumu と houjin_bangou を ATTACH しておく。"""
    cur = con.execute(f"select * from ({LOCAL}) union all by name select * from ({NATIONAL}) order by all")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def get(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def listed(page: str, pattern: str) -> dict[str, str]:
    """一覧のページのリンクから、文字が pattern に合う機関の名前と URL の組を作る。
    「札幌地方裁判所／札幌家庭裁判所／札幌地裁管内の簡易裁判所」は 2 つの機関に分ける。"""
    return {
        name: urljoin(page, href)
        for href, text in ANCHOR.findall(get(page))
        for name in re.split(r"[／/]", text.strip())
        if re.fullmatch(pattern, name)
    }


def wikidata(prop: str, keys: list[str]) -> dict[str, list[str]]:
    if not keys:
        return {}
    query = WIKIDATA % (" ".join(f'"{k}"' for k in keys), prop)
    req = Request(
        "https://query.wikidata.org/sparql",
        data=urlencode({"query": query}).encode(),
        headers={"Accept": "text/csv", "User-Agent": USER_AGENT},
    )
    with urlopen(req, timeout=120) as r:
        rows = list(csv.DictReader(io.StringIO(r.read().decode())))
    return {k: sorted({r["url"] for r in rows if r["key"] == k}) for k in keys}


def candidates(orgs: list[dict]) -> dict[str, list[str]]:
    """対象ごとの URL の候補。キーは key(org)。"""
    if not orgs:
        return {}
    courts = [o for o in orgs if o["organization_type"] in ("court", "public_prosecutors_office")]
    by_name = (
        {
            **listed(COURTS, r"\S+(高等|地方|家庭|簡易)裁判所"),
            **listed(PROSECUTORS, r"\S+(高等|地方)検察庁|最高検察庁"),
            **SUPREME_COURT,
        }
        if courts
        else {}
    )
    local = wikidata("P429", [o["local_government_code"] for o in orgs if o["local_government_code"]])
    national = wikidata("P3225", [o["legal_entity_number"] for o in orgs if not o["local_government_code"] and o["name"] not in by_name])
    return {
        key(o): [by_name[o["name"]]] if o["name"] in by_name else local.get(o["local_government_code"]) or national.get(o["legal_entity_number"]) or []
        for o in orgs
    }


def key(row: dict) -> str:
    """地方公共団体は全国地方公共団体コード、国の機関は法人番号で 1 行を決める。"""
    return row.get("local_government_code") or row["legal_entity_number"]
