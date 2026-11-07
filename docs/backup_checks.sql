SELECT 'clients' AS table_name, COUNT(*) AS row_count
FROM public.clients
UNION ALL
SELECT 'accounts', COUNT(*) FROM public.accounts
UNION ALL
SELECT 'documents', COUNT(*) FROM public.documents
UNION ALL
SELECT 'backup_practice.cashflows', COUNT(*)
FROM backup_practice.cashflows
ORDER BY table_name;

SELECT client_id, client_name
FROM public.clients
ORDER BY client_id;

SELECT record_id, client_id, amount
FROM backup_practice.cashflows
ORDER BY record_id;

SELECT
    COUNT(*) AS cashflow_count,
    COALESCE(SUM(amount), 0) AS net_amount,
    COALESCE(SUM(amount) FILTER (WHERE amount > 0), 0) AS positive_total,
    COALESCE(SUM(amount) FILTER (WHERE amount < 0), 0) AS negative_total
FROM backup_practice.cashflows;
