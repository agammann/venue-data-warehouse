-- Recompute each measure from unique source records, bypassing silver.
with raw as (
    select distinct * from {{ ref('bronze_sales') }}
), signed as (
    select event_id, channel,
        if(kind = 'sale', cents, '-' || cents)::bigint as amount
    from raw
), activity as (
    select distinct * from {{ ref('bronze_loyalty') }}
), expected as (
    select event_id, event_date::date as event_date,
        {% for channel in ['ticketing', 'concessions', 'merchandise'] %}
        coalesce((select sum(amount) from signed s
                  where s.event_id = e.event_id and channel = '{{ channel }}'), 0)
            as {{ channel }}_cents,
        {% endfor %}
        coalesce((select sum(amount) from signed s
                  where s.event_id = e.event_id), 0) as net_cents,
        case when e.has_loyalty then
            (select count(distinct member_id) from activity a where a.event_id = e.event_id)
        end as members,
        case when e.has_loyalty then
            coalesce((select sum(points::bigint) from activity a where a.event_id = e.event_id), 0)
        end as points
    from {{ ref('bronze_events') }} e
), actual as (
    select * from {{ ref('event_summary') }}
)
(select * from expected except all select * from actual)
union all
(select * from actual except all select * from expected)
