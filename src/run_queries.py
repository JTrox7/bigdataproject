# step 3: runs same 5 queries on all 3 models, times them and compares answers
# q1 point lookup: one flight by date, airline, flight number and origin
# q2 one-to-many: all departures from JFK on 2013-01-15
# q3 filter on child: arrivals at ORD more than 2 hours late
# q4 aggregate: average arrival delay per airline for whole year
# q5 update: rename ORD airport
# each query runs once as warm-up, then 5 timed runs, median in ms
import csv
import os
import statistics
import time

import psycopg
from pymongo import MongoClient

ORIGIN, DAY = "JFK", "2013-01-15"  # q1 and q2
DEST, LATE = "ORD", 120            # q3
RENAME = "ORD"                     # q5

pg = psycopg.connect("dbname=flights", autocommit=True)
cur = pg.cursor()
db = MongoClient("mongodb://localhost:27017")["flights"]
A = db.flights_embedded
B = db.airport_days


def sql(query, params=()):
    cur.execute(query, params)
    return cur.fetchall()


# q1 uses first JFK flight that day
q1_carrier, q1_num = sql("SELECT carrier, flight_number FROM flights WHERE origin=%s AND flight_date=%s "
                         "ORDER BY flight_id LIMIT 1", (ORIGIN, DAY))[0]
# save ORD's real name so i can put it back after q5
real_name = sql("SELECT name FROM airports WHERE iata=%s", (RENAME,))[0][0]


# ---------- q1 ----------
def q1_pg(i):
    return sql("SELECT f.*, c.name FROM flights f JOIN carriers c ON c.code = f.carrier "
               "WHERE f.flight_date=%s AND f.carrier=%s AND f.flight_number=%s AND f.origin=%s",
               (DAY, q1_carrier, q1_num, ORIGIN))


def q1_a(i):
    return [A.find_one({"date": DAY, "carrier.code": q1_carrier,
                        "flight_number": q1_num, "origin.iata": ORIGIN})]


def q1_b(i):
    # $elemMatch pulls just one flight out of day's list
    doc = B.find_one({"_id": f"{ORIGIN}|{DAY}"},
                     {"flights": {"$elemMatch": {"carrier.code": q1_carrier, "flight_number": q1_num}}})
    return doc["flights"]


# ---------- q2 ----------
def q2_pg(i):
    return sql("SELECT f.flight_number, c.name, d.name, d.city, f.crs_dep_time FROM flights f "
               "JOIN carriers c ON c.code = f.carrier JOIN airports d ON d.iata = f.dest "
               "WHERE f.origin=%s AND f.flight_date=%s ORDER BY f.crs_dep_time", (ORIGIN, DAY))


def q2_a(i):
    fields = {"flight_number": 1, "carrier.name": 1, "dest.name": 1, "dest.city": 1, "crs_dep_time": 1}
    return list(A.find({"origin.iata": ORIGIN, "date": DAY}, fields).sort("crs_dep_time", 1))


def q2_b(i):
    # whole answer sits in one document
    doc = B.find_one({"_id": f"{ORIGIN}|{DAY}"})
    return sorted(doc["flights"], key=lambda x: x["crs_dep_time"])


# ---------- q3 ----------
def q3_pg(i):
    return sql("SELECT f.flight_date, f.carrier, f.flight_number, o.city, f.arr_delay FROM flights f "
               "JOIN airports o ON o.iata = f.origin WHERE f.dest=%s AND f.arr_delay > %s", (DEST, LATE))


def q3_a(i):
    fields = {"date": 1, "carrier.code": 1, "flight_number": 1, "origin.city": 1, "arr_delay": 1}
    return list(A.find({"dest.iata": DEST, "arr_delay": {"$gt": LATE}}, fields))


def q3_b(i):
    # has to unpack ($unwind) every nested list before filtering
    return list(B.aggregate([
        {"$match": {"flights.dest.iata": DEST}},
        {"$unwind": "$flights"},
        {"$match": {"flights.dest.iata": DEST, "flights.arr_delay": {"$gt": LATE}}},
        {"$project": {"date": 1, "airport.city": 1, "flights.carrier.code": 1,
                      "flights.flight_number": 1, "flights.arr_delay": 1}},
    ]))


# ---------- q4 ----------
def q4_pg(i):
    return sql("SELECT c.name, round(avg(f.arr_delay)::numeric, 2), count(*) FROM flights f "
               "JOIN carriers c ON c.code = f.carrier GROUP BY c.name ORDER BY c.name")


def q4_a(i):
    return list(A.aggregate([
        {"$group": {"_id": "$carrier.name", "avg": {"$avg": "$arr_delay"}, "n": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ], allowDiskUse=True))


def q4_b(i):
    return list(B.aggregate([
        {"$unwind": "$flights"},
        {"$group": {"_id": "$flights.carrier.name", "avg": {"$avg": "$flights.arr_delay"}, "n": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ], allowDiskUse=True))


# ---------- q5 ----------
# each run uses new name (v1, v2...) so every run actually changes something
def q5_pg(i, name=None):
    name = name or f"{real_name} v{i}"
    cur.execute("UPDATE airports SET name=%s WHERE iata=%s", (name, RENAME))
    return cur.rowcount


def q5_a(i, name=None):
    name = name or f"{real_name} v{i}"
    # name copied into every flight, so both origin and dest copies need updating
    r1 = A.update_many({"origin.iata": RENAME}, {"$set": {"origin.name": name}})
    r2 = A.update_many({"dest.iata": RENAME}, {"$set": {"dest.name": name}})
    return r1.modified_count + r2.modified_count


def q5_b(i, name=None):
    name = name or f"{real_name} v{i}"
    r1 = B.update_many({"airport.iata": RENAME}, {"$set": {"airport.name": name}})
    # array_filters updates only ORD flights inside each nested list
    r2 = B.update_many({"flights.dest.iata": RENAME}, {"$set": {"flights.$[f].dest.name": name}},
                       array_filters=[{"f.dest.iata": RENAME}])
    return r1.modified_count + r2.modified_count


QUERIES = {
    "Q1 point lookup": [q1_pg, q1_a, q1_b],
    "Q2 one-to-many": [q2_pg, q2_a, q2_b],
    "Q3 filter on child": [q3_pg, q3_a, q3_b],
    "Q4 aggregate": [q4_pg, q4_a, q4_b],
    "Q5 update (rename airport)": [q5_pg, q5_a, q5_b],
}
MODELS = ["postgres_normalized", "mongo_A_flight_docs", "mongo_B_airport_day_docs"]

rows = []
for query, functions in QUERIES.items():
    for model, fn in zip(MODELS, functions):
        fn(0)  # warm-up, not counted
        times = []
        for i in range(1, 6):
            start = time.perf_counter()
            out = fn(i)
            times.append((time.perf_counter() - start) * 1000)
        size = out if isinstance(out, int) else len(out)  # q5 returns count of changed rows
        rows.append({"query": query, "model": model, "median_ms": round(statistics.median(times), 2),
                     "min_ms": round(min(times), 2), "max_ms": round(max(times), 2), "result_size": size})
        print(f"{query:28s} {model:26s} median {rows[-1]['median_ms']:>10.2f} ms   result_size={size}")

# put ORD's real name back in all 3 models
q5_pg(0, real_name)
q5_a(0, real_name)
q5_b(0, real_name)

# q1 to q4 should return same number of results in every model
print("\nCorrectness check (same result size across models?)")
for query in list(QUERIES)[:4]:
    counts = {r["model"]: r["result_size"] for r in rows if r["query"] == query}
    status = "MATCH" if len(set(counts.values())) == 1 else "DIFFERENT"
    print(f"  {query:28s} {status} {counts}")

os.makedirs("results", exist_ok=True)
with open("results/query_times.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print("\nSaved results/query_times.csv")
