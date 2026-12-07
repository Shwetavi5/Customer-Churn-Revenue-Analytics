{#- Same buckets as sql/analysis_queries.sql -#}
{% macro tenure_group(column) -%}
    case
        when {{ column }} < 12 then '0-11 months'
        when {{ column }} <= 24 then '12-24 months'
        when {{ column }} <= 48 then '25-48 months'
        else '49+ months'
    end
{%- endmacro %}

{% macro tenure_group_order(column) -%}
    case
        when {{ column }} < 12 then 1
        when {{ column }} <= 24 then 2
        when {{ column }} <= 48 then 3
        else 4
    end
{%- endmacro %}
