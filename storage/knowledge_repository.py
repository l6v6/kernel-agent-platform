"""SQLite implementation of the Phase 2 knowledge repository protocol."""
from contextlib import closing
import json
import sqlite3
from pathlib import Path

from contracts.knowledge import KnowledgeSearchQuery

_TABLES = {"operator": "operators", "kernel": "kernels", "hardware": "hardware",
           "experience": "optimization_experiences", "failure": "failure_cases"}


class SQLiteKnowledgeRepository:
    """Persist complete records in the existing database, with relational links."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("Use a file path; :memory: does not persist across connections")
        with closing(self._connect()) as con, con:
            for table in ("operators", "hardware"):
                con.execute(f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            con.execute("""CREATE TABLE IF NOT EXISTS kernels (
                id TEXT PRIMARY KEY, data TEXT NOT NULL,
                operator_id TEXT NOT NULL REFERENCES operators(id) ON DELETE RESTRICT)""")
            for table in ("optimization_experiences", "failure_cases"):
                required = "NOT NULL" if table == "optimization_experiences" else ""
                con.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
                    id TEXT PRIMARY KEY, data TEXT NOT NULL,
                    operator_id TEXT {required} REFERENCES operators(id) ON DELETE RESTRICT,
                    kernel_id TEXT REFERENCES kernels(id) ON DELETE RESTRICT,
                    hardware_id TEXT REFERENCES hardware(id) ON DELETE RESTRICT)""")
            con.execute("""CREATE TABLE IF NOT EXISTS kernel_hardware (
                kernel_id TEXT NOT NULL REFERENCES kernels(id) ON DELETE CASCADE,
                hardware_id TEXT NOT NULL REFERENCES hardware(id) ON DELETE RESTRICT,
                PRIMARY KEY (kernel_id, hardware_id))""")

    def _connect(self):
        con = sqlite3.connect(self.database_path, timeout=10)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    @staticmethod
    def _table(kind):
        try:
            return _TABLES[kind]
        except KeyError:
            raise ValueError(f"Unsupported knowledge type: {kind}") from None

    @staticmethod
    def _json(record):
        return json.dumps(record, ensure_ascii=False, allow_nan=False)

    @staticmethod
    def _columns(kind, record):
        if kind == "kernel":
            return {"operator_id": record["operator_id"]}
        if kind in ("experience", "failure"):
            return {key: record.get(key) for key in ("operator_id", "kernel_id", "hardware_id")}
        return {}

    @staticmethod
    def _links(con, record):
        con.execute("DELETE FROM kernel_hardware WHERE kernel_id = ?", (record["id"],))
        con.executemany("INSERT INTO kernel_hardware (kernel_id, hardware_id) VALUES (?, ?)",
                        [(record["id"], h) for h in record.get("hardware_ids", [])])

    def create_knowledge(self, knowledge_type, record):
        table = self._table(knowledge_type)
        cols = {"id": record["id"], "data": self._json(record), **self._columns(knowledge_type, record)}
        with closing(self._connect()) as con, con:
            con.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", tuple(cols.values()))
            if knowledge_type == "kernel":
                self._links(con, record)
        return json.loads(self._json(record))

    def save_experiment(self, records):
        """Publish a complete set of linked, backend-generated experiment records."""
        with closing(self._connect()) as con, con:
            for kind, record in records:
                table = self._table(kind)
                cols = {"id": record["id"], "data": self._json(record), **self._columns(kind, record)}
                placeholders = ", ".join("?" for _ in cols)
                inserted = con.execute(
                    f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders}) "
                    "ON CONFLICT(id) DO NOTHING", tuple(cols.values()),
                )
                if kind == "kernel" and inserted.rowcount:
                    self._links(con, record)

    def get_knowledge(self, knowledge_type, record_id):
        table = self._table(knowledge_type)
        with closing(self._connect()) as con:
            row = con.execute(f"SELECT data FROM {table} WHERE id = ?", (record_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def update_knowledge(self, knowledge_type, record_id, updates):
        table = self._table(knowledge_type)
        if "id" in updates and updates["id"] != record_id:
            raise ValueError("Cannot change a record ID")
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(f"SELECT data FROM {table} WHERE id = ?", (record_id,)).fetchone()
            if row is None:
                return None
            record = json.loads(row[0])
            record.update(updates)
            cols = {"data": self._json(record), **self._columns(knowledge_type, record)}
            con.execute(f"UPDATE {table} SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), record_id))
            if knowledge_type == "kernel":
                self._links(con, record)
        return record

    def delete_knowledge(self, knowledge_type, record_id):
        table = self._table(knowledge_type)
        with closing(self._connect()) as con, con:
            return con.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,)).rowcount > 0

    def has_references(self, knowledge_type, record_id):
        self._table(knowledge_type)
        refs = {"operator": [("kernels", "operator_id"), ("optimization_experiences", "operator_id"), ("failure_cases", "operator_id")],
                "kernel": [("optimization_experiences", "kernel_id"), ("failure_cases", "kernel_id")],
                "hardware": [("kernel_hardware", "hardware_id"), ("optimization_experiences", "hardware_id"), ("failure_cases", "hardware_id")]}
        with closing(self._connect()) as con:
            return any(con.execute(f"SELECT 1 FROM {table} WHERE {column} = ? LIMIT 1", (record_id,)).fetchone()
                       for table, column in refs.get(knowledge_type, []))

    @staticmethod
    def _matches(record, filters):
        for key, value in filters.items():
            if value is None or value == []:
                continue
            value = getattr(value, "value", value)
            if key == "keyword":
                searchable = " ".join(str(record.get(field) or "") for field in ("name", "description", "model", "error_message"))
                if str(value).casefold() not in searchable.casefold():
                    return False
            elif key == "tags":
                if not set(value).issubset(record.get("tags", [])):
                    return False
            elif key == "hardware_id" and "hardware_ids" in record:
                if value not in record["hardware_ids"]:
                    return False
            elif record.get(key) != value:
                return False
        return True

    @staticmethod
    def _page(limit, offset):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer from 1 to 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")

    def list_knowledge(self, knowledge_type, filters, limit, offset):
        self._page(limit, offset)
        table = self._table(knowledge_type)
        with closing(self._connect()) as con:
            rows = [json.loads(row[0]) for row in con.execute(f"SELECT data FROM {table}")]
        rows = [row for row in rows if self._matches(row, filters or {})]
        rows.sort(key=lambda row: (row["created_at"], row["id"]), reverse=True)
        return rows[offset:offset + limit], len(rows)

    def search_knowledge(self, query):
        query = KnowledgeSearchQuery.model_validate(query)
        filters = query.model_dump(mode="json", exclude={"type", "limit", "offset"})
        kinds = _TABLES if query.type == "all" else (query.type,)
        rows = []
        with closing(self._connect()) as con:
            con.execute("BEGIN")
            for kind in kinds:
                for (data,) in con.execute(f"SELECT data FROM {_TABLES[kind]}"):
                    record = json.loads(data)
                    if self._matches(record, filters):
                        rows.append({**record, "type": kind})
        rows.sort(key=lambda row: (row["created_at"], row["id"]), reverse=True)
        return rows[query.offset:query.offset + query.limit], len(rows)
