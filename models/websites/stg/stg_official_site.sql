{# 法人・団体ごとの今の公式サイト。main.py (巡回) と record.py (人の記録) が、公開中のバージョンを上書きして
   build/official_site.csv に書く #}

select
    nullif(legal_entity_number, '') as legal_entity_number,
    nullif(local_government_code, '') as local_government_code,
    name,
    organization_type,
    nullif(prefecture, '') as prefecture,
    nullif(website_url, '') as website_url,
    nullif(website_url_source, '') as website_url_source,
    nullif(recorded_by, '') as recorded_by,
    nullif(note, '') as note,
    cast(nullif(verified_at, '') as timestamptz) as verified_at,
    cast(nullif(last_checked_at, '') as timestamptz) as last_checked_at,
    cast(nullif(last_http_status, '') as integer) as last_http_status,
    nullif(last_page_title, '') as last_page_title
from {{ ref('raw_official_site') }}
