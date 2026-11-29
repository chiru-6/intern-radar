-- Every posting that is open in today's feeds must be open in the fact table.
select d.posting_key
from {{ ref('int_postings_deduped') }} d
left join {{ ref('fct_postings') }} f using (posting_key)
where d.is_active and (f.posting_key is null or not f.is_open)
