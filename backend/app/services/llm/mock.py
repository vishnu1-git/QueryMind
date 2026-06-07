from typing import Dict, Any, Optional
from app.services.llm.base import BaseLLMProvider

class MockLLMProvider(BaseLLMProvider):
    async def generate_sql(
        self,
        question: str,
        schema_context: str,
        dialect: str,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Offline SQL generator mock mapping keywords to clean template SQL."""
        q = question.lower()
        
        # Heuristics based on typical test queries
        if "customer" in q and "order" in q:
            sql = (
                "SELECT c.name, COUNT(o.id) AS total_orders, SUM(o.total_amount) AS total_spent "
                "FROM customers c "
                "LEFT JOIN orders o ON c.id = o.customer_id "
                "GROUP BY c.name "
                "ORDER BY total_spent DESC;"
            )
        elif "product" in q and ("price" in q or "expensive" in q):
            sql = (
                "SELECT name, price, category "
                "FROM products "
                "ORDER BY price DESC "
                "LIMIT 5;"
            )
        elif "reviews" in q or "rating" in q:
            sql = (
                "SELECT p.name AS product_name, AVG(r.rating) AS avg_rating, COUNT(r.id) AS review_count "
                "FROM products p "
                "JOIN reviews r ON p.id = r.product_id "
                "GROUP BY p.name "
                "ORDER BY avg_rating DESC;"
            )
        elif "city" in q or "location" in q:
            sql = (
                "SELECT city, COUNT(id) AS customer_count "
                "FROM customers "
                "GROUP BY city "
                "ORDER BY customer_count DESC;"
            )
        else:
            # Default query
            sql = "SELECT id, name, price FROM products LIMIT 10;"

        return {
            "sql": sql,
            "prompt_tokens": 120,
            "completion_tokens": 45
        }

    async def explain_query(
        self,
        question: str,
        sql_query: str,
        model: Optional[str] = None
    ) -> str:
        """Offline SQL explainer mock providing static, clear descriptions."""
        if "customers" in sql_query and "orders" in sql_query:
            return (
                "### Query Explanation\n\n"
                "This query retrieves the **list of customers** alongside their **order summaries**:\n"
                "1. It combines the `customers` and `orders` tables on the customer ID.\n"
                "2. It counts the total number of orders placed by each customer.\n"
                "3. It sums up the total spend for each customer.\n"
                "4. Finally, it sorts the list in descending order by the total amount spent."
            )
        elif "products" in sql_query and "price" in sql_query:
            return (
                "### Query Explanation\n\n"
                "This query retrieves the **top 5 most expensive products**:\n"
                "1. It queries the `products` table for name, price, and category.\n"
                "2. It sorts the products by their price from highest to lowest.\n"
                "3. It limits the results to the top 5 records."
            )
        elif "reviews" in sql_query:
            return (
                "### Query Explanation\n\n"
                "This query calculates product ratings:\n"
                "1. It joins `products` with the `reviews` table.\n"
                "2. It aggregates review records to compute average rating and count.\n"
                "3. It ranks products by average rating from highest to lowest."
            )
        else:
            return (
                "### Query Explanation\n\n"
                "This query fetches the product catalogs, returning name and price, limited to the first 10 rows."
            )
