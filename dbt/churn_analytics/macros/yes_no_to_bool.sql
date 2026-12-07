{#- 'Yes' -> true; 'No', 'No internet service', 'No phone service' -> false -#}
{% macro yes_no_to_bool(column) -%}
    (trim({{ column }}) = 'Yes')
{%- endmacro %}
