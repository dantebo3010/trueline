-- Monthly active users, counted by distinct account id.
SELECT date_trunc('month', seen_at) AS month,
       count(DISTINCT account_id) AS active_accounts
FROM events
WHERE event_name = 'session_start'
GROUP BY 1
ORDER BY 1 DESC;
