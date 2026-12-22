"""Model registration package used by Alembic and application code.

Import future model modules here so their tables are registered with the
shared metadata before Alembic inspects it.
"""

from app.db.base import Base

__all__ = ["Base"]
