{# 公式サイトの URL の変更と、人の記録。main.py (巡回) と record.py (人の記録) が、公開中のバージョンに追記して
   build/official_site_history.csv に書く #}

select
    nullif(legal_entity_number, '') as legal_entity_number,
    nullif(local_government_code, '') as local_government_code,
    name,
    event,
    nullif(website_url, '') as website_url,
    nullif(previous_website_url, '') as previous_website_url,
    nullif(recorded_by, '') as recorded_by,
    nullif(note, '') as note,
    cast(recorded_at as timestamptz) as recorded_at
from {{ ref('raw_official_site_history') }}
