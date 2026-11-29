-- Past run counts, read from data/state/daily_counts.parquet.
select
    run_date::date              as run_date,
    open_postings::bigint       as open_postings,
    new_postings::bigint        as new_postings,
    closed_postings::bigint     as closed_postings,
    companies_hiring::bigint    as companies_hiring
from {{ source('state', 'daily_counts') }}
