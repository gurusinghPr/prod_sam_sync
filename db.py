import os
from psycopg2 import pool
conn_pool = pool.SimpleConnectionPool(
            minconn=1,
            maxconn=10,
            user=os.getenv("DB_USERNAME"), password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"), database=os.getenv("DB_NAME")
        )
