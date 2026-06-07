import sqlglot
import sqlglot.expressions as exp
from pydantic import BaseModel
from typing import List, Tuple

class QueryPlan(BaseModel):
    tables: List[str]
    joins: int
    estimated_complexity: str  # "low", "medium", "high"
    limit_applied: bool
    modified_sql: str

class QueryPlanner:
    @staticmethod
    def plan_query(sql_query: str, dialect: str = "sqlite") -> QueryPlan:
        """Parses a query AST to extract metrics and apply resource gates (e.g. LIMIT clauses)."""
        # Convert dialect names to sqlglot standard
        sg_dialect = dialect
        if dialect == "postgresql":
            sg_dialect = "postgres"
            
        try:
            expression = sqlglot.parse_one(sql_query, read=sg_dialect)
        except Exception as e:
            # Fallback if parsing fails - return query as is
            return QueryPlan(
                tables=[],
                joins=0,
                estimated_complexity="low",
                limit_applied=False,
                modified_sql=sql_query
            )

        # 1. Detect CTE names to filter them out of queried table names
        ctes = [cte.alias.lower() for cte in expression.find_all(exp.CTE)]
        
        # 2. Extract table names
        table_names = []
        for table_node in expression.find_all(exp.Table):
            t_name = table_node.name.lower()
            if t_name not in ctes and t_name not in table_names:
                table_names.append(t_name)
                
        # 3. Count Join clauses
        join_count = len(list(expression.find_all(exp.Join)))
        
        # 4. Count Subqueries
        subquery_count = len(list(expression.find_all(exp.Subquery)))
        
        # 5. Estimate query complexity
        if join_count <= 1 and subquery_count == 0:
            complexity = "low"
        elif join_count <= 3 and subquery_count <= 1:
            complexity = "medium"
        else:
            complexity = "high"
            
        # 6. Estimate Result Size and inject/cap LIMIT clause
        limit_node = expression.find(exp.Limit)
        limit_applied = False
        
        if not limit_node:
            # Inject LIMIT 100
            expression = expression.limit(100)
            limit_applied = True
        else:
            # Extract limit literal and enforce a maximum of 500
            try:
                limit_expr = limit_node.expression
                if isinstance(limit_expr, exp.Literal):
                    limit_val = int(limit_expr.name)
                    if limit_val > 500:
                        limit_node.set("expression", exp.Literal.number(500))
                        limit_applied = True
            except Exception:
                pass
                
        modified_sql = expression.sql(dialect=sg_dialect)
        
        return QueryPlan(
            tables=table_names,
            joins=join_count,
            estimated_complexity=complexity,
            limit_applied=limit_applied,
            modified_sql=modified_sql
        )
