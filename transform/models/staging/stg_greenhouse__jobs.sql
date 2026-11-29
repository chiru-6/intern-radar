-- Greenhouse jobs. Present in the feed = open, so is_active is always true here;
-- closures show up as the job disappearing (handled in postings_state).
with src as (
    select company_key, company_name, fetched_at, record from {{ source('raw', 'greenhouse') }}
)

select
    'greenhouse:' || company_key || ':' || (record ->> 'id')           as posting_id,
    'greenhouse'                                                       as source,
    'greenhouse:' || company_key                                       as endpoint,
    company_name,
    trim(record ->> 'title')                                           as title,
    {{ categorize_title("record ->> 'title'") }}                       as category,
    true                                                               as is_active,
    {{ terms_from_title("record ->> 'title'") }}                       as terms,
    coalesce(try_cast(record ->> 'first_published' as timestamptz),
             try_cast(record ->> 'updated_at' as timestamptz))         as posted_at,
    try_cast(record ->> 'updated_at' as timestamptz)                   as updated_at,
    record ->> 'absolute_url'                                          as url,
    list_filter(
        string_split_regex(coalesce(record -> 'location' ->> 'name', ''), '\s*[;|]\s*|\s+or\s+'),
        lambda l: trim(l) <> ''
    )                                                                  as raw_locations,
    cast(null as varchar)                                              as sponsorship_flag,
    cast([] as varchar[])                                              as degrees,
    record ->> 'content'                                               as description_raw,
    cast(null as json)                                                 as salary_range,
    fetched_at
from src
