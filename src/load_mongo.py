# step 2b: loads two document models into mongodb
# model A (flights_embedded): one document per flight, airline and airports copied inside
# model B (airport_days): one document per airport per day, flights nested in list
import json
import time

import pandas as pd
from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["flights"]

flights = pd.read_csv("data/clean/flights.csv")
airports = pd.read_csv("data/clean/airports.csv").astype(object)
airports = airports.where(airports.notna(), None).set_index("iata").to_dict("index")
carriers = pd.read_csv("data/clean/carriers.csv").set_index("code")["name"].to_dict()


def num(x):
    # empty values (nan) become null in mongodb
    return None if pd.isna(x) else float(x)


def airport(code):
    a = airports[code]
    return {"iata": code, "name": a["name"], "city": a["city"], "state": a["state"]}


def carrier(code):
    return {"code": code, "name": carriers[code]}


def sizes(collection):
    # storage and index size in mb
    stats = next(db[collection].aggregate([{"$collStats": {"storageStats": {}}}]))["storageStats"]
    return round(stats["storageSize"] / 1e6, 1), round(stats["totalIndexSize"] / 1e6, 1)


def save(model, collection, load_s, index_s):
    data_mb, index_mb = sizes(collection)
    return {"model": model, "load_s": round(load_s, 2), "index_s": round(index_s, 2),
            "documents": db[collection].count_documents({}), "data_mb": data_mb, "index_mb": index_mb}


results = []

# model A: one document per flight
db.flights_embedded.drop()
start = time.perf_counter()
docs = []
for r in flights.itertuples(index=False):
    docs.append({
        "_id": int(r.flight_id),
        "date": r.flight_date,
        "flight_number": int(r.flight_number),
        "carrier": carrier(r.carrier),
        "origin": airport(r.origin),
        "dest": airport(r.dest),
        "crs_dep_time": int(r.crs_dep_time),
        "dep_delay": num(r.dep_delay),
        "arr_delay": num(r.arr_delay),
        "cancelled": int(r.cancelled),
        "distance": num(r.distance),
    })
    if len(docs) == 10000:  # insert in batches of 10,000
        db.flights_embedded.insert_many(docs)
        docs = []
if docs:
    db.flights_embedded.insert_many(docs)
load_s = time.perf_counter() - start

# same 3 indexes as postgresql
start = time.perf_counter()
db.flights_embedded.create_index(["date", "carrier.code", "flight_number", "origin.iata"])
db.flights_embedded.create_index(["origin.iata", "date"])
db.flights_embedded.create_index(["dest.iata", "arr_delay"])
index_s = time.perf_counter() - start
results.append(save("mongo_A_flight_docs", "flights_embedded", load_s, index_s))

# model B: one document per airport per day, id looks like "JFK|2013-01-15"
db.airport_days.drop()
start = time.perf_counter()
docs = []
for (origin, date), group in flights.groupby(["origin", "flight_date"], sort=False):
    nested = []
    for r in group.itertuples(index=False):
        nested.append({
            "flight_id": int(r.flight_id),
            "flight_number": int(r.flight_number),
            "carrier": carrier(r.carrier),
            "dest": airport(r.dest),
            "crs_dep_time": int(r.crs_dep_time),
            "dep_delay": num(r.dep_delay),
            "arr_delay": num(r.arr_delay),
            "cancelled": int(r.cancelled),
            "distance": num(r.distance),
        })
    docs.append({"_id": f"{origin}|{date}", "date": date, "airport": airport(origin), "flights": nested})
db.airport_days.insert_many(docs)
load_s = time.perf_counter() - start

# index on destination inside nested flights list
start = time.perf_counter()
db.airport_days.create_index("flights.dest.iata")
index_s = time.perf_counter() - start
results.append(save("mongo_B_airport_day_docs", "airport_days", load_s, index_s))

with open("logs/load_results.jsonl", "a") as f:
    for r in results:
        f.write(json.dumps(r) + "\n")
print(json.dumps(results, indent=2))
