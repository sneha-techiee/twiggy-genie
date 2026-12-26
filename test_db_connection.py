from backend.app.db import get_connection
connection = get_connection()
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
        cursor.execute("SELECT current_database(), current_user;")
        result = cursor.fetchone()
        print("Database connection successful!")
        print("Current Database:", result[0])
        print("Current User:", result[1])
finally:
    # close the connection
   
    connection.close()