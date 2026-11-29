-- Companies ranked by open postings, with how fast their postings tend to close.
select
    company_name,
    count(*) filter (where is_open)                                  as open_postings,
    count(*)                                                         as total_postings,
    count(*) filter (where is_open and category = 'Software')        as open_software,
    count(*) filter (where is_open and category = 'AI/ML/Data')      as open_ai_ml_data,
    quantile_cont(days_open, 0.5) filter (where not is_open and is_tracked)         as median_days_open,
    max(first_seen_on)                                               as latest_posting_on
from {{ ref('fct_postings') }}
group by company_name
