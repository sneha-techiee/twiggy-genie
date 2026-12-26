"""Apply unapplied, reviewed forward-only migrations and report preserved row counts."""
from pathlib import Path
from backend.app.db import get_connection

MIGRATIONS=sorted((Path(__file__).resolve().parent/"migrations").glob("*.sql"))

def main():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
            cur.execute("SELECT count(*) FROM orders"); order_count=cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM restaurants"); restaurant_count=cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM dishes"); dish_count=cur.fetchone()[0]
            print(f"Preserving current rows: {restaurant_count} restaurants, {dish_count} dishes, {order_count} orders.")
            cur.execute("SELECT name FROM schema_migrations")
            applied={row[0] for row in cur.fetchall()}
            for migration in MIGRATIONS:
                if migration.name in applied:
                    print(f"Already applied: {migration.name}.")
                    continue
                cur.execute(migration.read_text(encoding="utf-8"),prepare=False)
                cur.execute("INSERT INTO schema_migrations(name) VALUES(%s)",(migration.name,))
                print(f"Applied {migration.name}.")

if __name__=="__main__": main()
