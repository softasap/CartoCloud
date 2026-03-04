{# Common template macros and filters reference #}
{% macro icon(value) -%}
{%- if value -%}✓{%- else -%}✗{%- endif -%}
{%- endmacro %}

{% macro date(value) -%}
{%- if value -%}
  {%- if 'T' in value -%}
    {{ value.split('T')[0] }} {{ value.split('T')[1].split('.')[0][:5] }}
  {%- else -%}
    {{ value }}
  {%- endif -%}
{%- else -%}
  N/A
{%- endif -%}
{%- endmacro %}

{% macro arn_to_name(arn) -%}
{%- if arn and ':' in arn -%}
  {{ arn.split('/')[-1].split(':')[-1] }}
{%- elif arn -%}
  {{ arn }}
{%- else -%}
  N/A
{%- endif -%}
{%- endmacro %}

{% macro plural(count, singular, plural) -%}
{%- if count == 1 -%}{{ singular }}{%- else -%}{{ plural }}{%- endif -%}
{%- endmacro %}

{# Filter reference (implemented in Python):
  format_date(value) - Format ISO timestamp to readable date
  arn_to_name(value) - Extract resource name from ARN
  icon(value) - Render boolean icon (✓/✗)
  plural(count, singular, plural) - Pluralize word
  sort_by(iterable, attribute) - Sort list of dicts by attribute
  where(iterable, attribute, value) - Filter list by attribute value
#}
