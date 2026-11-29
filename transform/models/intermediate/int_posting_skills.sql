-- Skills mentioned in each posting's description, from the skills seed.
select
    p.posting_key,
    s.skill,
    s.skill_group
from {{ ref('int_postings_deduped') }} p
cross join {{ ref('skills') }} s
where p.has_description
  and case when s.case_sensitive
           then regexp_matches(p.description_text, s.pattern)
           else regexp_matches(p.description_text, s.pattern, 'i')
      end
