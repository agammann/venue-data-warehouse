select distinct event_id, channel, txn_id, kind, refund_of,
    case when kind = 'refund' then -1 else 1 end
        * cast(cents as bigint) as net_cents
from {{ ref('bronze_sales') }}
