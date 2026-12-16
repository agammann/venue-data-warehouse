with refunds as (
    select event_id, channel, refund_of as txn_id, -sum(net_cents) as refunded
    from {{ ref('silver_sales') }}
    where kind = 'refund'
    group by all
)
select r.*
from refunds r
left join {{ ref('silver_sales') }} s using (event_id, channel, txn_id)
where s.kind is distinct from 'sale' or r.refunded > s.net_cents
