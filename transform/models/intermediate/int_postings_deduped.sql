-- Collapse reposts and cross-source copies of the same role into one posting.
-- Two rows are the same posting when company, normalised title and the set of
-- normalised locations all match. The surviving row is the open one with the
-- richest data; facts known only by a duplicate (pay, degrees, earliest posting
-- date, sponsorship flag) are carried over from the group.
with location_keys as (
    select
        posting_id,
        string_agg(
            distinct coalesce(city, '') || '|' || coalesce(state_code, '') || '|' ||
                     coalesce(country, '') || '|' || is_remote::varchar,
            ';' order by coalesce(city, '') || '|' || coalesce(state_code, '') || '|' ||
                     coalesce(country, '') || '|' || is_remote::varchar
        ) as location_key
    from {{ ref('int_posting_locations') }}
    group by posting_id
),

keyed as (
    select
        u.*,
        md5(u.company_norm || '::' || u.title_norm || '::' || coalesce(l.location_key, '')) as posting_key
    from {{ ref('int_postings_unioned') }} u
    left join location_keys l using (posting_id)
),

ranked as (
    select
        *,
        row_number() over (
            partition by posting_key
            order by is_active desc, has_description desc, updated_at desc nulls last, posting_id
        ) as rank_in_group
    from keyed
),

group_facts as (
    select
        posting_key,
        count(*)                                                   as duplicate_count,
        list_sort(list_distinct(list(source)))                     as sources,
        min(posted_at)                                             as first_posted_at,
        max(updated_at)                                            as last_updated_at,
        bool_or(is_active)                                         as any_active,
        list_sort(list_distinct(flatten(list(terms))))             as all_terms,
        list_sort(list_distinct(flatten(list(degrees))))           as all_degrees,
        max_by(sponsorship, case sponsorship when 'unknown' then 0 else 1 end) as best_sponsorship,
        max_by(pay_hourly_low, pay_hourly_low is not null)         as g_pay_hourly_low,
        max_by(pay_hourly_high, pay_hourly_high is not null)       as g_pay_hourly_high,
        max_by(pay_low, pay_low is not null)                       as g_pay_low,
        max_by(pay_high, pay_high is not null)                     as g_pay_high,
        max_by(pay_unit, pay_unit is not null)                     as g_pay_unit
    from keyed
    group by posting_key
)

select
    r.posting_key,
    r.posting_id,
    r.source,
    r.endpoint,
    r.company_name,
    r.company_norm,
    r.title,
    r.title_norm,
    r.category,
    g.any_active                                     as is_active,
    list_filter(g.all_terms, lambda t: t <> 'N/A' or len(g.all_terms) = 1) as terms,
    g.first_posted_at                                as posted_at,
    g.last_updated_at                                as updated_at,
    r.url,
    r.raw_locations,
    g.all_degrees                                    as degrees,
    g.best_sponsorship                               as sponsorship,
    r.description_text,
    r.has_description,
    g.g_pay_low                                      as pay_low,
    g.g_pay_high                                     as pay_high,
    g.g_pay_unit                                     as pay_unit,
    g.g_pay_hourly_low                               as pay_hourly_low,
    g.g_pay_hourly_high                              as pay_hourly_high,
    g.duplicate_count,
    g.sources
from ranked r
join group_facts g using (posting_key)
where r.rank_in_group = 1
