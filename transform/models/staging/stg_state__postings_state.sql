-- Yesterday's posting lifecycle, read from data/state/postings_state.parquet.
select
    posting_key::varchar   as posting_key,
    endpoint::varchar      as endpoint,
    company_name::varchar  as company_name,
    category::varchar      as category,
    first_seen_on::date    as first_seen_on,
    seen_open_on::date     as seen_open_on,
    last_seen_on::date     as last_seen_on,
    closed_on::date        as closed_on
from {{ source('state', 'postings_state') }}
