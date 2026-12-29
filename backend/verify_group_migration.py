"""Read-only verification for the shared group order migration."""
from backend.app.db import get_connection


def main():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT name FROM schema_migrations WHERE name=%s", ("003_shared_group_orders.sql",))
        row = cur.fetchone()
        print("migration:", row[0] if row else "missing")
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s AND table_name=ANY(%s) ORDER BY table_name", ("public", ["group_orders", "group_order_members", "group_order_items"]))
        print("tables:", ", ".join(row[0] for row in cur.fetchall()))
        cur.execute("SELECT count(*) FROM group_orders")
        print("existing groups:", cur.fetchone()[0])


if __name__ == "__main__":
    main()
