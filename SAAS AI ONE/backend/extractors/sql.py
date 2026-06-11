# WBS 1A.4.5 — Extractor: SQL-databases (PostgreSQL, MySQL, MSSQL)
# Uses SQLAlchemy 2.x for multi-dialect support
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import create_engine, inspect, text

from extractors.base import BaseExtractor, Document, ExtractionError

# Max rows per table to prevent memory exhaustion on large databases
_MAX_ROWS_PER_TABLE = 10_000


class SQLExtractor(BaseExtractor):
    """Extracts table contents from PostgreSQL, MySQL, or MSSQL databases."""

    @property
    def source_system(self) -> str:
        return "sql"

    def _required(self, key: str) -> str:
        val = self._credentials.get(key)
        if not val:
            raise ExtractionError(f"SQL: ontbrekende credential '{key}'")
        return val

    def _build_dsn(self) -> str:
        """Build a SQLAlchemy connection string from credentials."""
        dialect = self._credentials.get("dialect", "postgresql")
        host = self._required("host")
        port = self._credentials.get("port", "5432")
        database = self._required("database")
        username = self._required("username")
        password = self._required("password")

        driver_map = {
            "postgresql": "postgresql+psycopg2",
            "mysql": "mysql+pymysql",
            "mssql": "mssql+pyodbc",
        }
        driver = driver_map.get(dialect, "postgresql+psycopg2")
        dsn = f"{driver}://{username}:{password}@{host}:{port}/{database}"
        if dialect == "mssql":
            dsn += "?driver=ODBC+Driver+17+for+SQL+Server"
        return dsn

    def _get_tables(self) -> List[str]:
        """Return list of tables to extract — from credentials or all tables."""
        tables_config = self._credentials.get("tables", "")
        if tables_config:
            return [t.strip() for t in tables_config.split(",") if t.strip()]
        return []  # will be discovered via inspect()

    def _row_to_text(self, row: Dict, table: str) -> str:
        parts = [f"{col}: {val}" for col, val in row.items() if val is not None]
        return f"Tabel: {table}\n" + "\n".join(parts)

    async def test_connection(self) -> bool:
        try:
            engine = create_engine(self._build_dsn(), pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:
            raise ExtractionError(f"SQL verbindingstest mislukt: {exc}") from exc
        return True

    async def extract(self) -> List[Document]:
        return await self._extract_since(None)

    async def extract_delta(self, since: Optional[datetime] = None) -> List[Document]:
        return await self._extract_since(since)

    async def _extract_since(self, since: Optional[datetime]) -> List[Document]:
        try:
            engine = create_engine(self._build_dsn(), pool_pre_ping=True)
        except Exception as exc:
            raise ExtractionError(f"SQL DSN ongeldig: {exc}") from exc

        configured_tables = self._get_tables()
        documents: List[Document] = []

        try:
            with engine.connect() as conn:
                inspector = inspect(engine)
                tables = configured_tables or inspector.get_table_names()

                for table in tables:
                    try:
                        # Discover columns — look for a primary key and updated_at
                        columns = inspector.get_columns(table)
                        col_names = [c["name"] for c in columns]
                        pk_col = next(
                            (c["name"] for c in inspector.get_pk_constraint(table).get("constrained_columns", [])),
                            col_names[0] if col_names else "id",
                        )

                        # Build query with optional delta filter
                        updated_col = next(
                            (c for c in col_names if c in ("updated_at", "modified_at", "gewijzigd_op", "datum")),
                            None,
                        )
                        if since and updated_col:
                            query = text(
                                f"SELECT * FROM {table} WHERE {updated_col} > :since LIMIT {_MAX_ROWS_PER_TABLE}"
                            ).bindparams(since=since)
                        else:
                            query = text(f"SELECT * FROM {table} LIMIT {_MAX_ROWS_PER_TABLE}")

                        result = conn.execute(query)
                        rows = result.mappings().all()

                        for row in rows:
                            row_dict = dict(row)
                            record_id = str(row_dict.get(pk_col, ""))
                            documents.append(
                                Document(
                                    content=self._row_to_text(row_dict, table),
                                    source_system=self.source_system,
                                    record_id=f"{table}/{record_id}",
                                    title=f"{table} #{record_id}",
                                    metadata={"table": table, "pk_col": pk_col},
                                )
                            )
                    except Exception:
                        continue  # skip tables with permission errors

        except Exception as exc:
            raise ExtractionError(f"SQL extractie mislukt: {exc}") from exc
        finally:
            engine.dispose()

        return documents
