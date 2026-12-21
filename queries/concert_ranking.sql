WITH detail AS (
    SELECT event_date, event_name, turnstile, reported_usd,
           reported_usd / turnstile AS rate,
           coalesce(list_sum([rental_usd, concessions_usd, catering_usd, alcohol_usd,
                              grill_usd, backstage_catering_usd, merchandise_usd,
                              parking_usd, other_usd]), 0)::BIGINT AS components_usd
    FROM concerts
    WHERE year(event_date) = 2015
)
SELECT rank() OVER (ORDER BY rate DESC) AS revenue_rank,
       event_date, event_name, turnstile, reported_usd,
       round(rate, 2)::DECIMAL(12,2) AS usd_per_admission, components_usd,
       components_usd - reported_usd AS variance_usd
FROM detail
ORDER BY revenue_rank, event_date, event_name;
