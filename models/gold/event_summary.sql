with sales as (
    select event_id,
        sum(net_cents) filter (channel = 'ticketing') as ticketing,
        sum(net_cents) filter (channel = 'concessions') as concessions,
        sum(net_cents) filter (channel = 'merchandise') as merchandise,
        sum(net_cents) as net_cents
    from {{ ref('silver_sales') }}
    group by event_id
), loyalty as (
    select event_id, count(distinct member_id) as members, sum(points) as points
    from {{ ref('silver_loyalty') }}
    group by event_id
)
select event_id, cast(event_date as date) as event_date,
    coalesce(ticketing, 0) as ticketing_cents,
    coalesce(concessions, 0) as concessions_cents,
    coalesce(merchandise, 0) as merchandise_cents,
    coalesce(net_cents, 0) as net_cents,
    case when has_loyalty then coalesce(members, 0) end as members,
    case when has_loyalty then coalesce(points, 0) end as points
from {{ ref('bronze_events') }}
left join sales using (event_id)
left join loyalty using (event_id)
