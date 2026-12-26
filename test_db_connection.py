from backend.app.db import get_connection
connection = get_connection()
# It returns a connection object through which Python communicates with PostgreSQL
# connection object provides a method called cursor
# cursor = connection.cursor()

# executing sql query using a cursor and fetch the result
# now we will use cursor 
# python application(our fastapi backend) --> database connection(psycopg connection) --> cursor (executes sql and retrieves query results )--> postgresql(executes sql and returns result ) 


# now we will fetch the result of the query using cursor.fetchall() method
# now lets use try/finally block to close it even if query fails
try:
    with connection.cursor() as cursor:
        # execute a query to get the current database and user
        # cursor.execute("SELECT current_database(), current_user;")
        # result = cursor.fetchone()
        # print("Database connection successful!")
        # print("Current Database:", result[0])
        # print("Current User:", result[1])
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_type = 'BASE TABLE'
            ORDER BY table_name;
            
        """)
        # order by table_name; - orders the result set by the table_name column in ascending order. This ensures that the list of tables is returned in alphabetical order based on their names.
# information_schema.tables, think of it as a catalog that contains metadata about all the tables in the database. It provides information about the structure of the database, including table names, column names, data types, and other relevant details. By querying this view, we can retrieve a list of all the tables present in the public schema of our PostgreSQL database.

        tables = cursor.fetchall() # fetchall() retrieves all the rows returned by the query and stores them in the tables variable as a list of tuples. Each tuple represents a row, and each element within the tuple corresponds to a column value.

        print("Tables created in Neon PostgreSQL:")

        for table in tables:
            print(table[0])

        print("Total tables:", len(tables))

finally:
    # close the connection
   connection.close()