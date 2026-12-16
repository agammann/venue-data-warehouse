select event_id, activity_id
from {{ ref('silver_loyalty') }}
group by all
having count(*) > 1
