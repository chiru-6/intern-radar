-- Lifecycle of every posting ever seen, merged with yesterday's state.
-- Written back to data/state/postings_state.parquet by `radar export`.
--
--   first_seen_on  first day the posting existed (backfilled from its posted date)
--   seen_open_on   first run that saw it open. Null = it was already closed when the
--                  pipeline first saw it, so its close date is approximate and it is
--                  left out of time-to-close stats.
--   last_seen_on   last run that saw it in any feed
--   closed_on      day it was marked closed or dropped out of its feed; null = open
--
-- If an endpoint failed this run (e.g. one Greenhouse board timed out), its postings
-- are not closed just because they are missing.
{% set failed = var('failed_endpoints', []) %}
{% set run_date = "date '" ~ var('run_date') ~ "'" %}

with current_postings as (
    select posting_key, endpoint, company_name, category, is_active, posted_at, updated_at
    from {{ ref('int_postings_deduped') }}
),

prior as (
    select * from {{ ref('stg_state__postings_state') }}
)

select
    coalesce(c.posting_key, p.posting_key)                         as posting_key,
    coalesce(c.endpoint, p.endpoint)                               as endpoint,
    coalesce(c.company_name, p.company_name)                       as company_name,
    coalesce(c.category, p.category)                               as category,
    coalesce(p.first_seen_on, least(c.posted_at::date, {{ run_date }})) as first_seen_on,
    coalesce(p.seen_open_on, case when c.is_active then {{ run_date }} end) as seen_open_on,
    case when c.posting_key is not null then {{ run_date }} else p.last_seen_on end as last_seen_on,
    case
        when c.posting_key is null and p.endpoint in (
            {%- for e in failed %}'{{ e }}'{{ ", " if not loop.last }}{% endfor %}
            {%- if not failed %}null{% endif %}
        ) then p.closed_on
        when c.posting_key is null then coalesce(p.closed_on, {{ run_date }})
        when c.is_active then null
        -- seen open before, closed now: close it today (runs are daily, so within a day)
        when p.posting_key is not null and p.closed_on is null then {{ run_date }}
        -- closed the first time we see it: the source's update date is the best guess
        else coalesce(p.closed_on, least(c.updated_at::date, {{ run_date }}))
    end                                                            as closed_on
from current_postings c
full outer join prior p using (posting_key)
