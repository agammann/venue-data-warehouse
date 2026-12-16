with expected(event_id, event_date, ticketing, concessions, merchandise, net, members, points) as (
    values ('HL-01', date '2026-06-01', 12000, 1750, 2400, 16150, 2, 120),
           ('HL-02', date '2026-06-02', 9000, 1900, 0, 10900, 1, 90)
)
select * from expected
except all
select * from {{ ref('event_summary') }}
