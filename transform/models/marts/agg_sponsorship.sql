-- What open postings say about visa sponsorship, overall and for those with a description.
select
    coalesce(category, 'All')                         as category,
    sponsorship,
    count(*)                                          as open_postings,
    count(*) filter (where has_description)           as described_postings
from {{ ref('fct_postings') }}
where is_open
group by grouping sets ((category, sponsorship), (sponsorship))
