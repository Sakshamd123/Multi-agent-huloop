"""
Mirrors demo-microservices/shared-schema/schema.sql. Used by the static
dependency analyzer to know which identifiers appearing in a SQL string are
actually schema columns (vs. arbitrary variable names).
"""

SCHEMA = {
    "orders": ["id", "user_id", "product_id", "quantity", "status", "total_amount", "created_at"],
    "refunds": ["id", "order_id", "user_id", "amount", "reason", "status", "created_at"],
    "inventory": ["id", "product_id", "warehouse_id", "quantity", "reorder_threshold", "updated_at"],
}
