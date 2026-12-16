select *
from {{ ref('bronze_loyalty') }}
where (
    event_id in (select event_id from {{ ref('bronze_events') }})
    and regexp_full_match(activity_id, '[A-Z0-9]+')
    and regexp_full_match(member_id, '[A-Z0-9]+')
    and regexp_full_match(points, '-?[1-9][0-9]*')
    and try_cast(points as bigint) is not null
) is not true
