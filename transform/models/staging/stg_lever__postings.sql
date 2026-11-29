-- Lever postings. Description = intro + every list section (HTML) + closing text.
with src as (
    select company_key, company_name, fetched_at, record from {{ source('raw', 'lever') }}
)

select
    'lever:' || company_key || ':' || (record ->> 'id')                as posting_id,
    'lever'                                                            as source,
    'lever:' || company_key                                            as endpoint,
    company_name,
    trim(record ->> 'text')                                            as title,
    {{ categorize_title("record ->> 'text'") }}                        as category,
    true                                                               as is_active,
    {{ terms_from_title("record ->> 'text'") }}                        as terms,
    make_timestamp(((record ->> 'createdAt')::bigint) * 1000)          as posted_at,
    make_timestamp(((record ->> 'createdAt')::bigint) * 1000)          as updated_at,
    record ->> 'hostedUrl'                                             as url,
    coalesce(
        nullif(from_json(record -> 'categories' -> 'allLocations', '["VARCHAR"]'), []),
        list_filter([record -> 'categories' ->> 'location'], lambda l: l is not null)
    )                                                                  as raw_locations,
    cast(null as varchar)                                              as sponsorship_flag,
    cast([] as varchar[])                                              as degrees,
    concat_ws(chr(10),
        record ->> 'descriptionPlain',
        array_to_string(
            list_transform(
                coalesce(from_json(record -> 'lists', '[{"text": "VARCHAR", "content": "VARCHAR"}]'), []),
                lambda s: coalesce(s.text, '') || chr(10) || coalesce(s.content, '')
            ),
            chr(10)
        ),
        record ->> 'additionalPlain'
    )                                                                  as description_raw,
    record -> 'salaryRange'                                            as salary_range,
    fetched_at
from src
