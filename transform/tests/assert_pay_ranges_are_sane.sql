-- Parsed pay must be a sane intern rate: low <= high, between $10 and $300 per hour.
select posting_key, pay_hourly_low, pay_hourly_high
from {{ ref('fct_postings') }}
where pay_hourly_low is not null
  and (pay_hourly_low > pay_hourly_high or pay_hourly_low < 10 or pay_hourly_high > 300)
