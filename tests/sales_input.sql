select *
from {{ ref('bronze_sales') }}
where (
    event_id in (select event_id from {{ ref('bronze_events') }})
    and channel in ('ticketing', 'concessions', 'merchandise')
    and {{ valid_id('txn_id') }}
    and regexp_full_match(cents, '[1-9][0-9]*')
    and try_cast(cents as bigint) is not null
    and ((kind = 'sale' and refund_of is null)
      or (kind = 'refund' and {{ valid_id('refund_of') }}))
) is not true
