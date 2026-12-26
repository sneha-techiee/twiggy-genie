# writing a function called get_connection()
# loads .env file using load_dotenv()
# reads database url using os.getenv()
# can also raise a RuntimeError if the database url is not found in the .env file
# returns a connection by psycopg.connect() using the database url

#load environment variables
from dotenv import load_dotenv
import psycopg
import os

def get_connection():
   load_dotenv() # load environment variable 
   #retreive database url 
   database_url = os.getenv("DATABASE_URL")
   # check whether DATABASE_URL exists
   if not database_url:
        raise RuntimeError("DATABASE_URL not found in .env")
   # it establishes a connection to postgresql and returns a connection object that can be used to interact with the database.
   # returns a postgresql connection object using the database url
   return psycopg.connect(database_url)

