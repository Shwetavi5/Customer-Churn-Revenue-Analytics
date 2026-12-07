{#- Generic test: column >= 0 (no dbt_utils dependency needed). -#}
{% test non_negative(model, column_name) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} < 0
{% endtest %}
