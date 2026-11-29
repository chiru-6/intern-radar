-- Hourly pay (midpoint of each posted range) by category, open and recently closed postings.
select
    coalesce(category, 'All')                        as category,
    count(*)                                         as postings_with_pay,
    round(quantile_cont(pay_hourly_mid, 0.10), 2)    as p10_hourly,
    round(quantile_cont(pay_hourly_mid, 0.25), 2)    as p25_hourly,
    round(quantile_cont(pay_hourly_mid, 0.50), 2)    as median_hourly,
    round(quantile_cont(pay_hourly_mid, 0.75), 2)    as p75_hourly,
    round(quantile_cont(pay_hourly_mid, 0.90), 2)    as p90_hourly
from {{ ref('fct_postings') }}
where pay_hourly_mid is not null
group by grouping sets ((category), ())
