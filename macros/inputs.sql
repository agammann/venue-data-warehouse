{% macro input_csv(name) %}
    {% if execute %}
        from read_csv('{{ var("input_dir") }}/{{ name }}.csv',
            header=true, auto_detect=false, delim=',', quote='"', escape='"',
            columns={
                {% for column in var("headers")[name] %}
                '{{ column }}': 'varchar'{{ "," if not loop.last }}
                {% endfor %}
            })
    {% endif %}
{% endmacro %}

{% macro valid_id(column) %}
    ({{ column }} <> '' and not regexp_matches({{ column }}, '^\p{Z}|\p{Z}$|\p{Cc}|\p{Cf}'))
{% endmacro %}
