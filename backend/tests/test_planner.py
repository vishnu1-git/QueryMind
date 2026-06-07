import pytest
from app.planner.planner import QueryPlanner

def test_extract_tables_single():
    sql = "SELECT id, name FROM customers WHERE city = 'New York';"
    plan = QueryPlanner.plan_query(sql, dialect="sqlite")
    assert plan.tables == ["customers"]
    assert plan.joins == 0
    assert plan.estimated_complexity == "low"

def test_extract_tables_join():
    sql = (
        "SELECT c.name, o.total_amount "
        "FROM customers c "
        "INNER JOIN orders o ON c.id = o.customer_id "
        "LEFT JOIN order_items i ON o.id = i.order_id;"
    )
    plan = QueryPlanner.plan_query(sql, dialect="sqlite")
    # Verify both tables are extracted (ordering may vary, sort to check)
    assert sorted(plan.tables) == sorted(["customers", "orders", "order_items"])
    assert plan.joins == 2
    assert plan.estimated_complexity == "medium"

def test_count_joins():
    sql_no_join = "SELECT * FROM products;"
    plan_no = QueryPlanner.plan_query(sql_no_join, dialect="sqlite")
    assert plan_no.joins == 0

    sql_three_joins = (
        "SELECT * FROM t1 "
        "JOIN t2 ON t1.id = t2.id "
        "JOIN t3 ON t2.id = t3.id "
        "JOIN t4 ON t3.id = t4.id;"
    )
    plan_three = QueryPlanner.plan_query(sql_three_joins, dialect="sqlite")
    assert plan_three.joins == 3

def test_complexity_rating():
    # Low complexity
    plan_low = QueryPlanner.plan_query("SELECT * FROM products LIMIT 10;", dialect="sqlite")
    assert plan_low.estimated_complexity == "low"

    # Medium complexity (2 joins, 1 subquery)
    sql_med = (
        "SELECT name FROM products WHERE id IN (SELECT product_id FROM order_items) "
        "UNION SELECT name FROM products p JOIN reviews r ON p.id = r.product_id;"
    )
    plan_med = QueryPlanner.plan_query(sql_med, dialect="sqlite")
    assert plan_med.estimated_complexity == "medium"

    # High complexity (4 joins)
    sql_high = (
        "SELECT * FROM customers c "
        "JOIN orders o ON c.id = o.customer_id "
        "JOIN order_items i ON o.id = i.order_id "
        "JOIN products p ON i.product_id = p.id "
        "JOIN reviews r ON p.id = r.product_id;"
    )
    plan_high = QueryPlanner.plan_query(sql_high, dialect="sqlite")
    assert plan_high.estimated_complexity == "high"

def test_limit_injection():
    # If query lacks a LIMIT, we should append LIMIT 100
    sql = "SELECT name, price FROM products WHERE category = 'Electronics';"
    plan = QueryPlanner.plan_query(sql, dialect="sqlite")
    assert plan.limit_applied is True
    assert "LIMIT 100" in plan.modified_sql

def test_limit_cap():
    # If query has LIMIT > 500, we should cap it at 500
    sql = "SELECT name FROM products LIMIT 1000;"
    plan = QueryPlanner.plan_query(sql, dialect="sqlite")
    assert plan.limit_applied is True
    assert "LIMIT 500" in plan.modified_sql

    # If query has safe LIMIT, leave it alone
    sql_safe = "SELECT name FROM products LIMIT 50;"
    plan_safe = QueryPlanner.plan_query(sql_safe, dialect="sqlite")
    assert plan_safe.limit_applied is False
    assert "LIMIT 50" in plan_safe.modified_sql
