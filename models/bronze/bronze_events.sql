select *, {{ var('has_loyalty', false) }} as has_loyalty
{{ input_csv('events') }}
