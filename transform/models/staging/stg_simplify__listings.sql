-- One row per Simplify listing, typed and renamed. Hidden listings are dropped.
with src as (
    select fetched_at, record from {{ source('raw', 'simplify') }}
)

select
    'simplify:' || (record ->> 'id')                                   as posting_id,
    'simplify'                                                         as source,
    'simplify'                                                         as endpoint,
    trim(record ->> 'company_name')                                    as company_name,
    trim(record ->> 'title')                                           as title,
    {{ canonical_category("record ->> 'category'") }}                  as category,
    (record ->> 'active')::boolean                                     as is_active,
    coalesce(nullif(from_json(record -> 'terms', '["VARCHAR"]'), []), ['N/A']) as terms,
    to_timestamp((record ->> 'date_posted')::bigint)                   as posted_at,
    to_timestamp((record ->> 'date_updated')::bigint)                  as updated_at,
    record ->> 'url'                                                   as url,
    from_json(record -> 'locations', '["VARCHAR"]')                    as raw_locations,
    case record ->> 'sponsorship'
        when 'Offers Sponsorship' then 'sponsorship_available'
        when 'Does Not Offer Sponsorship' then 'no_sponsorship'
        when 'U.S. Citizenship is Required' then 'citizenship_required'
    end                                                                as sponsorship_flag,
    coalesce(from_json(record -> 'degrees', '["VARCHAR"]'), [])        as degrees,
    cast(null as varchar)                                              as description_raw,
    cast(null as json)                                                 as salary_range,
    fetched_at
from src
where coalesce((record ->> 'is_visible')::boolean, true)
