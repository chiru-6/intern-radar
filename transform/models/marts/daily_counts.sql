-- One row per pipeline run. Today's row is recomputed; past rows come from state,
-- so re-running on the same day replaces that day instead of adding a duplicate.
{% set run_date = "date '" ~ var('run_date') ~ "'" %}

with today as (
    select
        {{ run_date }}                                                   as run_date,
        count(*) filter (where s.closed_on is null)                      as open_postings,
        count(*) filter (where s.first_seen_on = {{ run_date }})         as new_postings,
        count(*) filter (where s.closed_on = {{ run_date }})             as closed_postings,
        count(distinct f.company_name) filter (where f.is_open)          as companies_hiring
    from {{ ref('postings_state') }} s
    left join {{ ref('fct_postings') }} f using (posting_key)
)

select * from {{ ref('stg_state__daily_counts') }}
where run_date <> {{ run_date }}
union all
select * from today
