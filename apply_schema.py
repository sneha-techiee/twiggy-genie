# purpose - It creates the actual database structure in our Neon PostgreSQL database by executing the SQL we designed in schema.sql.
# it takes those sql instructions and executes them against our actual postgresql database on Neon
from pathlib import Path
from backend.app.db import get_connection 
# a path is simply the address of a file or folder on your computer
schema_path = Path(__file__).parent / "backend" / "schema.sql"
connection = get_connection() # this reuses our existing database connection logic from db.py
schema_sql = schema_path.read_text(encoding="utf-8") # read_text is a method provided by path class 
# this reads contents of backend.schema.sql into a python string variable called schema_sql. Now we can execute this sql against our database using psycopg connection object.
# Encoding tells Python how to decode those bytes into text. UTF-8 is a widely used standard and is appropriate for our SQL file.
print("Schema file exists:", schema_path.exists()) # checks whether the file is present
print("Schema file:", schema_path)
try:
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute(schema_sql, prepare=False)

    print("Database schema created successfully!")

except Exception:
    print("Schema creation failed. Transaction rolled back.")
    raise

finally:
    connection.close()