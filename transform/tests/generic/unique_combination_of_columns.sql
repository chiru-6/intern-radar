{#- Same idea as dbt_utils.unique_combination_of_columns, without the package
    dependency (so CI needs no `dbt deps` network call). -#}
{% test unique_combination_of_columns(model, columns) %}
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
