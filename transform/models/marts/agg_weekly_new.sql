-- New postings per ISO week and category (by first posted date), for the trend chart.
select
    date_trunc('week', first_seen_on)::date   as week_start,
    category,
    count(*)                                  as new_postings,
    count(*) filter (where is_open)           as still_open
from {{ ref('fct_postings') }}
group by all
order by week_start, category
