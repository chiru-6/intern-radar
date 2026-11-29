-- One row per (posting, location). Turns free-text locations such as "SF", "Texas",
-- "Toronto, ON, CAN" and "Remote in USA" into city / state / country / remote.
with exploded as (
    select
        posting_id,
        unnest(raw_locations)                             as raw_location,
        unnest(generate_series(1, len(raw_locations)))    as location_index
    from {{ ref('int_postings_unioned') }}
    where len(raw_locations) > 0
),

prepared as (
    select
        posting_id,
        location_index,
        trim(raw_location)                                                          as raw_location,
        lower(trim(raw_location))                                                   as loc_lower,
        regexp_matches(lower(raw_location), '\bremote\b|\banywhere\b|work from home') as mentions_remote,
        -- "Remote in USA" / "Remote - US" / "US Remote" / "Remote (Canada)" -> "usa" / "us" / "canada"
        trim(regexp_replace(regexp_replace(lower(raw_location),
            '\bremote\b|\banywhere\b|work from home|\bin\b|\bbased\b|[()\-–,/:]', ' ', 'g'),
            '\s+', ' ', 'g'))                                                       as remote_rest,
        list_transform(string_split(raw_location, ','), lambda x: trim(x))               as parts
    from exploded
    where trim(raw_location) <> ''
),

keyed as (
    select
        *,
        len(parts)              as n_parts,
        parts[1]                as first_part,
        upper(parts[2])         as second_upper,
        lower(parts[2])         as second_lower,
        lower(parts[-1])        as last_lower
    from prepared
),

parsed as (
    select
        k.posting_id,
        k.location_index,
        k.raw_location,
        coalesce(a.is_remote::boolean, k.mentions_remote)  as is_remote,
        case
            when a.raw_location is not null then nullif(a.city, '')
            when k.mentions_remote then null
            when k.n_parts = 1 and (s1.state_code is not null or c1.country is not null) then null
            else k.first_part
        end                                                 as city,
        case
            when a.raw_location is not null then nullif(a.state_code, '')
            when k.mentions_remote then rs.state_code
            when k.n_parts = 1 then s1.state_code
            when k.n_parts = 2 then coalesce(s2.state_code, s2n.state_code)
            else coalesce(sl.state_code, case when cl.country = 'United States' then s2.state_code end)
        end                                                 as state_code,
        case
            when a.raw_location is not null and nullif(a.country, '') is not null then a.country
            when k.mentions_remote then coalesce(rc.country, case when rs.state_code is not null then 'United States' end)
            when k.n_parts = 1 then coalesce(c1.country, case when s1.state_code is not null then 'United States' end)
            when k.n_parts = 2 then coalesce(
                case when s2.state_code is not null or s2n.state_code is not null then 'United States' end,
                case when pv.province_code is not null then 'Canada' end,
                cl.country,
                k.parts[2])
            else coalesce(case when sl.state_code is not null then 'United States' end, cl.country, k.parts[-1])
        end                                                 as country
    from keyed k
    left join {{ ref('location_aliases') }} a  on a.raw_location = k.loc_lower
    left join {{ ref('us_states') }} s1        on k.n_parts = 1 and lower(s1.state_name) = k.loc_lower
    left join {{ ref('country_aliases') }} c1  on k.n_parts = 1 and c1.alias = k.loc_lower
    left join {{ ref('us_states') }} s2        on k.n_parts >= 2 and s2.state_code = k.second_upper
    left join {{ ref('us_states') }} s2n       on k.n_parts = 2 and lower(s2n.state_name) = k.second_lower
    left join {{ ref('us_states') }} sl        on k.n_parts >= 3 and sl.state_code = upper(k.parts[-1])
    left join {{ ref('canada_provinces') }} pv on k.n_parts >= 2 and pv.province_code = k.second_upper
    left join {{ ref('country_aliases') }} cl  on k.n_parts >= 2 and cl.alias = k.last_lower
    left join {{ ref('country_aliases') }} rc  on k.mentions_remote and rc.alias = k.remote_rest
    left join {{ ref('us_states') }} rs        on k.mentions_remote and (lower(rs.state_name) = k.remote_rest)
)

select
    posting_id,
    location_index,
    raw_location,
    city,
    state_code,
    country,
    is_remote,
    case
        when is_remote then 'Remote' || coalesce(' (' || coalesce(state_code, country) || ')', '')
        when city is not null and state_code is not null then city || ', ' || state_code
        when city is not null and country is not null then city || ', ' || country
        when state_code is not null then state_code
        else coalesce(country, city, raw_location)
    end                                                     as location_label
from parsed
