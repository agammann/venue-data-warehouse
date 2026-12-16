select *
from {{ ref('bronze_loyalty') }}
where (
    event_id in (select event_id from {{ ref('bronze_events') }})
    and {{ valid_id('activity_id') }}
    and {{ valid_id('member_id') }}
    and regexp_full_match(points, '-?[1-9][0-9]*')
    and try_cast(points as bigint) is not null
) is not true
