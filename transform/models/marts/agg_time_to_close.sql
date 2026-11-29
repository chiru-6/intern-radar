-- How long postings stay open before closing, by category: "how fast do I need to apply?"
-- Reads lifecycle state, so postings that dropped out of their feed count too.
-- Only postings the pipeline watched go from open to closed are included; the
-- source's own timestamps can't tell when a role closed.
select
    coalesce(category, 'All')                                       as category,
    count(*)                                                        as closed_postings,
    quantile_cont(closed_on - first_seen_on, 0.25)                  as p25_days,
    quantile_cont(closed_on - first_seen_on, 0.5)                   as median_days,
    quantile_cont(closed_on - first_seen_on, 0.75)                  as p75_days,
    round(avg((closed_on - first_seen_on <= 14)::int) * 100, 1)     as pct_closed_within_14d
from {{ ref('postings_state') }}
where closed_on is not null and seen_open_on is not null and closed_on >= first_seen_on
group by grouping sets ((category), ())
