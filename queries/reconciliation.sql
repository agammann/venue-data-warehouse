WITH comparisons AS (
    SELECT year, 'categories' AS source,
           sum(h.attendance) AS detail_attendance, t.attendance AS published_attendance,
           sum(h.revenue_usd) AS detail_usd, t.revenue_usd AS published_usd
    FROM history h JOIN totals t USING (year)
    GROUP BY ALL
    UNION ALL
    SELECT h.year, 'concerts', sum(c.turnstile), h.attendance,
           sum(c.reported_usd), h.revenue_usd
    FROM concerts c JOIN history h ON year(c.event_date) = h.year
    WHERE h.year = 2015 AND h.event_type = 'Concerts'
    GROUP BY ALL
)
SELECT year, source, detail_attendance, published_attendance,
       detail_attendance - published_attendance AS attendance_delta,
       detail_usd, published_usd, detail_usd - published_usd AS delta_usd
FROM comparisons
ORDER BY year, source;
