-- Count each source key once even when equal amounts offset in gold.
with expected as (
    select distinct event_id, channel, txn_id from {{ ref('bronze_sales') }}
    union all
    select distinct event_id, 'loyalty', activity_id from {{ ref('bronze_loyalty') }}
), actual as (
    select event_id, channel, txn_id from {{ ref('silver_sales') }}
    union all
    select event_id, 'loyalty', activity_id from {{ ref('silver_loyalty') }}
)
(select * from expected except all select * from actual)
union all
(select * from actual except all select * from expected)
