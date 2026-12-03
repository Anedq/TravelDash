-- Run on the local test database with the demo catalog already populated.
-- Each of the first three queries should return zero rows.
SELECT o.id
FROM orders AS o
LEFT JOIN users AS u ON u.id = o.user_id
WHERE u.id IS NULL;

SELECT lower(email) AS email, count(*) AS copies
FROM users
GROUP BY lower(email)
HAVING count(*) > 1;

SELECT id
FROM users
WHERE email IS NULL OR btrim(email) = '';

-- Record the initial price, the changed price inside the transaction,
-- and the restored initial price after ROLLBACK. Run the block together.
BEGIN;
SELECT id, name, price FROM products ORDER BY id LIMIT 1;
UPDATE products
SET price = price + 1
WHERE id = (SELECT id FROM products ORDER BY id LIMIT 1)
RETURNING id, name, price;
ROLLBACK;
SELECT id, name, price FROM products ORDER BY id LIMIT 1;
