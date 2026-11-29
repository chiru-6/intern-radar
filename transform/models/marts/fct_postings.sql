-- The posting fact table: one row per unique posting currently in the feeds,
-- with lifecycle dates, normalised locations, skills and pay.
{% set run_date = "date '" ~ var('run_date') ~ "'" %}

with locs as (
    select
        posting_id,
        list(location_label order by location_index)                         as locations,
        list(distinct state_code) filter (where state_code is not null)      as us_states,
        bool_or(country = 'United States' or (is_remote and country is null)) as is_us,
        bool_or(is_remote)                                                   as is_remote,
        bool_and(is_remote)                                                  as is_remote_only,
        arg_min(country, location_index)                                     as primary_country,
        arg_min(location_label, location_index)                              as primary_location
    from {{ ref('int_posting_locations') }}
    group by posting_id
),

skills as (
    select posting_key, list(skill order by skill) as skills
    from {{ ref('int_posting_skills') }}
    group by posting_key
)

select
    d.posting_key,
    d.posting_id,
    d.source,
    d.sources,
    d.duplicate_count,
    d.company_name,
    d.title,
    d.category,
    d.terms,
    list_contains(d.terms, 'Summer 2027')                         as is_summer_2027,
    d.url,
    coalesce(l.locations, [])                                     as locations,
    l.primary_location,
    l.primary_country,
    coalesce(l.us_states, [])                                     as us_states,
    coalesce(l.is_us, false)                                      as is_us,
    coalesce(l.is_remote, false)                                  as is_remote,
    coalesce(l.is_remote_only, false)                             as is_remote_only,
    d.degrees,
    case when len(d.degrees) = 0 then null
         else list_has_any(d.degrees, ['Master''s', 'MBA'])  end  as accepts_masters,
    d.sponsorship,
    d.has_description,
    coalesce(sk.skills, [])                                       as skills,
    d.pay_low,
    d.pay_high,
    d.pay_unit,
    d.pay_hourly_low,
    d.pay_hourly_high,
    round((d.pay_hourly_low + d.pay_hourly_high) / 2, 2)          as pay_hourly_mid,
    d.posted_at,
    d.updated_at,
    s.first_seen_on,
    s.closed_on,
    s.closed_on is null                                           as is_open,
    s.seen_open_on is not null                                    as is_tracked,
    coalesce(s.closed_on, {{ run_date }}) - s.first_seen_on       as days_open
from {{ ref('int_postings_deduped') }} d
join {{ ref('postings_state') }} s using (posting_key)
left join locs l using (posting_id)
left join skills sk using (posting_key)
