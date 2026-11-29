-- Share of open postings (that have a full description) mentioning each skill.
with base as (
    select posting_key, category from {{ ref('fct_postings') }}
    where is_open and has_description
),
totals as (
    select coalesce(category, 'All') as category, count(*) as described_postings
    from base group by grouping sets ((category), ())
),
counts as (
    select coalesce(b.category, 'All') as category, k.skill, any_value(k.skill_group) as skill_group, count(*) as postings
    from base b join {{ ref('int_posting_skills') }} k using (posting_key)
    group by grouping sets ((b.category, k.skill), (k.skill))
)
select
    c.category, c.skill, c.skill_group, c.postings, t.described_postings,
    round(100.0 * c.postings / t.described_postings, 1) as pct_of_postings
from counts c join totals t using (category)
