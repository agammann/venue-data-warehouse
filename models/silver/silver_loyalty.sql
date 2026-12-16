select distinct event_id, activity_id, member_id, cast(points as bigint) as points
from {{ ref('bronze_loyalty') }}
