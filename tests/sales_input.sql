select *
from {{ ref('bronze_sales') }}
where (
    event_id in (select event_id from {{ ref('bronze_events') }})
    and channel in ('ticketing', 'concessions', 'merchandise')
    and regexp_full_match(txn_id, '[A-Z0-9]+')
    and regexp_full_match(cents, '[1-9][0-9]*')
    and try_cast(cents as bigint) is not null
    and ((kind = 'sale' and refund_of is null)
      or (kind = 'refund' and regexp_full_match(refund_of, '[A-Z0-9]+')))
) is not true
