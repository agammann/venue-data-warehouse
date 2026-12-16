select event_id
from {{ ref('bronze_events') }}
group by event_id
having count(*) <> 1
    or regexp_full_match(event_id, 'HL-[0-9]{2}') is not true
    or min(try_cast(event_date as date)) is null
