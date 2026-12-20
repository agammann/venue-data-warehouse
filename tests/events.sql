select event_id
from {{ ref('bronze_events') }}
group by event_id
having count(*) <> 1
    or {{ valid_id('event_id') }} is not true
    or regexp_full_match(min(event_date), '[0-9]{4}-[0-9]{2}-[0-9]{2}') is not true
    or min(event_date) like '0000-%'
    or min(try_cast(event_date as date)) is null

union all

select null as event_id
where not exists (select 1 from {{ ref('bronze_events') }})
