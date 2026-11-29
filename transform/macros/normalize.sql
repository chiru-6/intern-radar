{#- Text normalisation used for deduplication keys. -#}

{% macro normalize_title(col) -%}
trim(regexp_replace(
  regexp_replace(
    lower({{ col }}),
    '\b(summer|fall|autumn|winter|spring)\b|\b20[0-9]{2}\b|\b(intern(ship)?s?|co-?ops?)\b|[^a-z0-9+#]+',
    ' ', 'g'),
  '\s+', ' ', 'g'))
{%- endmacro %}

{% macro normalize_company(col) -%}
trim(regexp_replace(
  regexp_replace(
    lower({{ col }}),
    '\b(inc|llc|ltd|corp|corporation|co|company|technologies|technology|plc|gmbh)\b\.?|[^a-z0-9]+',
    ' ', 'g'),
  '\s+', ' ', 'g'))
{%- endmacro %}

{#- Category for ATS postings, matching Simplify's top-level buckets. Order matters:
    a "Machine Learning Hardware Intern" is Hardware, a "Data Engineer" is AI/ML/Data. -#}
{% macro categorize_title(col) -%}
case
  when regexp_matches(lower({{ col }}), 'quant|trading|trader') then 'Quant'
  when regexp_matches(lower({{ col }}), 'hardware|electrical|asic|fpga|firmware|embedded|silicon|vlsi|mechanical|rf |analog|chip') then 'Hardware'
  when regexp_matches(lower({{ col }}), 'product manag|\bpm\b|product owner|program manag') then 'Product'
  when regexp_matches(lower({{ col }}), 'machine learning|\bml\b|\bai\b|data|research scien|scientist|analytics|analyst') then 'AI/ML/Data'
  when regexp_matches(lower({{ col }}), 'software|engineer|developer|\bswe\b|backend|frontend|full.?stack|devops|security|infrastructure|mobile|\bios\b|android|platform') then 'Software'
  else 'Other'
end
{%- endmacro %}

{#- Simplify uses a few long-form category names on newer rows. -#}
{% macro canonical_category(col) -%}
case {{ col }}
  when 'Software Engineering' then 'Software'
  when 'Data Science, AI & Machine Learning' then 'AI/ML/Data'
  when 'Quantitative Finance' then 'Quant'
  when 'Product Management' then 'Product'
  else coalesce({{ col }}, 'Other')
end
{%- endmacro %}

{% macro terms_from_title(col) -%}
coalesce(
  nullif(list_distinct(list_transform(
    regexp_extract_all({{ col }}, '(?i)(?:summer|fall|winter|spring)\s*20[0-9]{2}'),
    lambda t: upper(t[1]) || lower(regexp_extract(t, '^[A-Za-z]+')[2:]) || ' ' || regexp_extract(t, '20[0-9]{2}')
  )), []),
  ['N/A']
)
{%- endmacro %}
