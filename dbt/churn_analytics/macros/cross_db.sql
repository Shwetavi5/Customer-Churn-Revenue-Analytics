{#- Helpers that compile to SQL valid on both PostgreSQL and Snowflake. -#}

{#- boolean -> 1/0. (Avoids `bool::int`, which isn't portable.) -#}
{% macro bool_to_int(column) -%}
    (case when {{ column }} then 1 else 0 end)
{%- endmacro %}

{#- Explicit-precision decimal. Never cast to bare `numeric`: Snowflake reads it
    as NUMBER(38,0) and would round every rate to 0 or 1. -#}
{% macro to_decimal(expr, precision=18, scale=6) -%}
    cast({{ expr }} as decimal({{ precision }}, {{ scale }}))
{%- endmacro %}
