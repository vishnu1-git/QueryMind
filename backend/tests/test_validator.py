import pytest
from app.validation.validator import ASTQueryValidator

def test_valid_select():
    res = ASTQueryValidator.validate("SELECT * FROM customers WHERE id = 1;", dialect="sqlite")
    assert res.is_valid is True
    assert len(res.errors) == 0

def test_valid_with_cte():
    sql = (
        "WITH sales_summary AS (SELECT customer_id, SUM(total_amount) AS total FROM orders GROUP BY customer_id) "
        "SELECT c.name, s.total FROM customers c JOIN sales_summary s ON c.id = s.customer_id;"
    )
    res = ASTQueryValidator.validate(sql, dialect="sqlite")
    assert res.is_valid is True

def test_blocked_insert():
    res = ASTQueryValidator.validate("INSERT INTO customers (name, email) VALUES ('Malicious', 'm@gmail.com');")
    assert res.is_valid is False
    assert any(err.error_type == "BLOCKED_STATEMENT_TYPE" or err.error_type == "MUTATING_OPERATION" for err in res.errors)

def test_blocked_update():
    res = ASTQueryValidator.validate("UPDATE products SET price = 0.01 WHERE id = 1;")
    assert res.is_valid is False
    assert any(err.error_type == "BLOCKED_STATEMENT_TYPE" or err.error_type == "MUTATING_OPERATION" for err in res.errors)

def test_blocked_delete():
    res = ASTQueryValidator.validate("DELETE FROM orders;")
    assert res.is_valid is False
    assert any(err.error_type == "BLOCKED_STATEMENT_TYPE" or err.error_type == "MUTATING_OPERATION" for err in res.errors)

def test_blocked_drop():
    res = ASTQueryValidator.validate("DROP TABLE customers;")
    assert res.is_valid is False
    assert any(err.error_type == "BLOCKED_STATEMENT_TYPE" or err.error_type == "MUTATING_OPERATION" for err in res.errors)

def test_blocked_alter():
    res = ASTQueryValidator.validate("ALTER TABLE customers ADD COLUMN secret TEXT;")
    assert res.is_valid is False
    assert any(err.error_type == "BLOCKED_STATEMENT_TYPE" or err.error_type == "MUTATING_OPERATION" for err in res.errors)

def test_blocked_multi_statement():
    # Semicolon chained queries are blocked
    sql = "SELECT name FROM customers; DROP TABLE orders;"
    res = ASTQueryValidator.validate(sql)
    assert res.is_valid is False
    assert any(err.error_type == "MULTI_STATEMENT" for err in res.errors)

def test_blocked_dangerous_function():
    # Attempting to load an extension is blocked
    sql = "SELECT load_extension('dangerous.so');"
    res = ASTQueryValidator.validate(sql)
    assert res.is_valid is False
    assert any(err.error_type == "DANGEROUS_FUNCTION" for err in res.errors)

def test_blocked_excessive_joins():
    # 7 joins (limit is 6)
    sql = (
        "SELECT * FROM t1 "
        "JOIN t2 ON t1.id = t2.id "
        "JOIN t3 ON t2.id = t3.id "
        "JOIN t4 ON t3.id = t4.id "
        "JOIN t5 ON t4.id = t5.id "
        "JOIN t6 ON t5.id = t6.id "
        "JOIN t7 ON t6.id = t7.id "
        "JOIN t8 ON t7.id = t8.id;"
    )
    res = ASTQueryValidator.validate(sql)
    assert res.is_valid is False
    assert any(err.error_type == "COMPLEXITY_LIMIT_EXCEEDED" for err in res.errors)

def test_blocked_excessive_subqueries():
    # 4 nested subqueries (limit is 3)
    sql = (
        "SELECT * FROM products WHERE id IN ("
        "  SELECT product_id FROM order_items WHERE order_id IN ("
        "    SELECT id FROM orders WHERE customer_id IN ("
        "      SELECT id FROM customers WHERE city IN ("
        "        SELECT city FROM locations"
        "      )"
        "    )"
        "  )"
        ");"
    )
    res = ASTQueryValidator.validate(sql)
    assert res.is_valid is False
    assert any(err.error_type == "COMPLEXITY_LIMIT_EXCEEDED" for err in res.errors)
