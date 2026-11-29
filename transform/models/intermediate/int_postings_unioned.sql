-- Every posting from every source in one shape, with ATS text features joined on.
with listings as (
    select * exclude (description_raw, salary_range) from {{ ref('stg_simplify__listings') }}
    union all by name
    select * exclude (description_raw, salary_range) from {{ ref('stg_greenhouse__jobs') }}
    union all by name
    select * exclude (description_raw, salary_range) from {{ ref('stg_lever__postings') }}
)

select
    l.posting_id,
    l.source,
    l.endpoint,
    l.company_name,
    {{ normalize_company('l.company_name') }}                         as company_norm,
    l.title,
    {{ normalize_title('l.title') }}                                  as title_norm,
    l.category,
    l.is_active,
    l.terms,
    l.posted_at,
    l.updated_at,
    l.url,
    l.raw_locations,
    l.degrees,
    coalesce(l.sponsorship_flag, t.sponsorship_signal, 'unknown')     as sponsorship,
    t.description_text,
    t.description_text is not null                                    as has_description,
    t.pay_low,
    t.pay_high,
    t.pay_unit,
    t.pay_hourly_low,
    t.pay_hourly_high,
    t.pay_source
from listings l
left join {{ ref('int_ats_text') }} t using (posting_id)
where l.title is not null and l.company_name is not null
