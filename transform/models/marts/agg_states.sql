-- Open US postings by state and category (a posting listed in 3 states counts in each).
select
    s.state_code,
    st.state_name,
    f.category,
    count(*) as open_postings
from {{ ref('fct_postings') }} f, unnest(f.us_states) as s(state_code)
join {{ ref('us_states') }} st using (state_code)
where f.is_open
group by all
