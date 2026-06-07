import sqlglot
import sqlglot.expressions as exp
from pydantic import BaseModel
from typing import List, Optional

class ValidationError(BaseModel):
    error_type: str
    message: str
    blocked_node: Optional[str] = None

class ValidationResult(BaseModel):
    is_valid: bool
    errors: List[ValidationError] = []

class ASTQueryValidator:
    @staticmethod
    def validate(sql_query: str, dialect: str = "sqlite") -> ValidationResult:
        """Parses a query into an AST to enforce strict read-only execution, single-statement limits, and complexity bounds."""
        sg_dialect = dialect
        if dialect == "postgresql":
            sg_dialect = "postgres"
            
        errors = []
        
        # 1. Multi-statement verification (block semicolon chained executions)
        try:
            statements = sqlglot.parse(sql_query, read=sg_dialect)
            if len(statements) > 1:
                errors.append(ValidationError(
                    error_type="MULTI_STATEMENT",
                    message="Multiple SQL statements are not allowed. Execution is limited to a single SELECT query."
                ))
                return ValidationResult(is_valid=False, errors=errors)
                
            expression = statements[0] if statements else None
            if not expression:
                errors.append(ValidationError(
                    error_type="EMPTY_STATEMENT",
                    message="No SQL statement was provided."
                ))
                return ValidationResult(is_valid=False, errors=errors)
        except Exception as e:
            errors.append(ValidationError(
                error_type="PARSE_ERROR",
                message=f"SQL syntax parsing failed: {str(e)}"
            ))
            return ValidationResult(is_valid=False, errors=errors)

        # 2. Core Statement type enforcement (Only SELECT or WITH/CTE statements allowed)
        if not isinstance(expression, exp.Select):
            errors.append(ValidationError(
                error_type="BLOCKED_STATEMENT_TYPE",
                message=f"Only SELECT or WITH queries are permitted. Blocked statement type: {expression.__class__.__name__}",
                blocked_node=expression.sql()[:50]
            ))
            return ValidationResult(is_valid=False, errors=errors)

        # 3. Detect mutating keywords and tables/procedures alterations in AST walk
        blocked_keywords = {"insert", "update", "delete", "drop", "alter", "create", "truncate", "pragma", "command", "schema"}
        for node in expression.walk():
            node_class_name = node.__class__.__name__.lower()
            if any(kw in node_class_name for kw in blocked_keywords):
                is_pragma = "pragma" in node_class_name
                errors.append(ValidationError(
                    error_type="BLOCKED_SYSTEM_COMMAND" if is_pragma else "MUTATING_OPERATION",
                    message=f"PRAGMA commands are blocked." if is_pragma else f"Data modification or schema alteration commands are blocked. Detected: {node.__class__.__name__}",
                    blocked_node=node.sql()[:50]
                ))
                break

        # 4. Check for dangerous system functions
        dangerous_functions = {"load_extension", "xp_cmdshell", "exec", "eval"}
        
        # Check anonymous functions (unknown to AST parser but formatted like func_name())
        for func in expression.find_all(exp.Anonymous):
            if func.name.lower() in dangerous_functions:
                errors.append(ValidationError(
                    error_type="DANGEROUS_FUNCTION",
                    message=f"Dangerous database system function blocked: {func.name}",
                    blocked_node=func.sql()[:50]
                ))
                
        # Check standard parsed function nodes
        for func in expression.find_all(exp.Func):
            if func.sql_name().lower() in dangerous_functions:
                errors.append(ValidationError(
                    error_type="DANGEROUS_FUNCTION",
                    message=f"Dangerous database system function blocked: {func.sql_name()}",
                    blocked_node=func.sql()[:50]
                ))

        # 5. Check Complexity limits (Joins <= 6, Subqueries <= 3)
        join_count = len(list(expression.find_all(exp.Join)))
        subquery_count = len(list(expression.find_all(exp.Subquery)))
        
        if join_count > 6:
            errors.append(ValidationError(
                error_type="COMPLEXITY_LIMIT_EXCEEDED",
                message=f"Query complexity limit exceeded: Joins count is {join_count} (maximum allowed is 6)."
            ))
            
        if subquery_count > 3:
            errors.append(ValidationError(
                error_type="COMPLEXITY_LIMIT_EXCEEDED",
                message=f"Query complexity limit exceeded: Subquery nesting depth is {subquery_count} (maximum allowed is 3)."
            ))

        return ValidationResult(is_valid=len(errors) == 0, errors=errors)
