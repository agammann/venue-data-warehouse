select event_id
from {{ ref('event_summary') }}
group by event_id
having event_id is null or count(*) <> 1
