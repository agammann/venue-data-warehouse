select event_id, channel, txn_id
from {{ ref('silver_sales') }}
group by all
having count(*) > 1
