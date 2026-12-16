WITH detail AS (
    SELECT event_date, event_name, turnstile, reported_usd,
           reported_usd / turnstile AS rate,
           coalesce(rental_usd, 0) + coalesce(concessions_usd, 0)
           + coalesce(catering_usd, 0) + coalesce(alcohol_usd, 0)
           + coalesce(grill_usd, 0) + coalesce(backstage_catering_usd, 0)
           + coalesce(merchandise_usd, 0) + coalesce(parking_usd, 0)
           + coalesce(other_usd, 0) AS components_usd
    FROM concerts
    WHERE year(event_date) = 2015
)
SELECT rank() OVER (ORDER BY rate DESC) AS revenue_rank,
       event_date, event_name, turnstile, reported_usd,
       round(rate, 2)::DECIMAL(12,2) AS usd_per_admission, components_usd,
       components_usd - reported_usd AS variance_usd
FROM detail
ORDER BY revenue_rank, event_date, event_name;
