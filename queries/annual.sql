SELECT h.year, h.event_type, h.attendance, h.revenue_usd,
       round(h.revenue_usd / h.attendance, 2)::DECIMAL(12,2) AS usd_per_admission,
       h.attendance - p.attendance AS yoy_attendance,
       h.revenue_usd - p.revenue_usd AS yoy_revenue_usd,
       round(100.0 * h.revenue_usd / t.revenue_usd, 2)::DECIMAL(12,2) AS revenue_share_pct
FROM history h
JOIN totals t USING (year)
LEFT JOIN history p ON p.year = h.year - 1 AND p.event_type = h.event_type
ORDER BY h.year, h.event_type;
