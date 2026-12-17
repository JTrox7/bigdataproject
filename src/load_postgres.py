# step 2a: loads relational model into postgresql (3 normalized tables)
import json
import time

import psycopg

# each airline and airport name stored once, flights point to them with foreign keys
SCHEMA = """
DROP TABLE IF EXISTS flights, airports, carriers;

CREATE TABLE carriers (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE airports (
    iata  TEXT PRIMARY KEY,
    name  TEXT,
    city  TEXT,
    state TEXT,
    lat   DOUBLE PRECISION,
    lon   DOUBLE PRECISION
);

CREATE TABLE flights (
    flight_id     BIGINT PRIMARY KEY,
    flight_date   DATE NOT NULL,
    carrier       TEXT NOT NULL REFERENCES carriers(code),
    flight_number INT  NOT NULL,
    origin        TEXT NOT NULL REFERENCES airports(iata),
    dest          TEXT NOT NULL REFERENCES airports(iata),
    crs_dep_time  INT,
    dep_delay     DOUBLE PRECISION,
    arr_delay     DOUBLE PRECISION,
    cancelled     INT,
    distance      DOUBLE PRECISION
);
"""

# one index for each of my first 3 queries
INDEXES = """
CREATE INDEX idx_flights_lookup ON flights (flight_date, carrier, flight_number, origin);
CREATE INDEX idx_flights_origin_date ON flights (origin, flight_date);
CREATE INDEX idx_flights_dest_delay ON flights (dest, arr_delay);
ANALYZE;
"""


def copy_csv(cur, table, path):
    # COPY loads whole csv at once, much faster than inserting row by row
    with open(path) as f:
        columns = f.readline().strip()
        with cur.copy(f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv)") as copy:
            copy.write(f.read())


result = {"model": "postgres_normalized"}

# local login as my own user, no password needed
with psycopg.connect("dbname=flights") as con, con.cursor() as cur:
    start = time.perf_counter()
    cur.execute(SCHEMA)
    copy_csv(cur, "carriers", "data/clean/carriers.csv")
    copy_csv(cur, "airports", "data/clean/airports.csv")
    copy_csv(cur, "flights", "data/clean/flights.csv")
    con.commit()
    result["load_s"] = round(time.perf_counter() - start, 2)

    start = time.perf_counter()
    cur.execute(INDEXES)
    con.commit()
    result["index_s"] = round(time.perf_counter() - start, 2)

    # row counts
    for table in ["flights", "airports", "carriers"]:
        cur.execute(f"SELECT count(*) FROM {table}")
        result[table] = cur.fetchone()[0]

    # storage size for data and indexes
    cur.execute("SELECT sum(pg_table_size(t)), sum(pg_indexes_size(t)) "
                "FROM unnest(ARRAY['flights', 'airports', 'carriers']::regclass[]) AS t")
    data_bytes, index_bytes = cur.fetchone()
    result["data_mb"] = round(float(data_bytes) / 1e6, 1)
    result["index_mb"] = round(float(index_bytes) / 1e6, 1)

with open("logs/load_results.jsonl", "a") as f:
    f.write(json.dumps(result) + "\n")
print(json.dumps(result, indent=2))
