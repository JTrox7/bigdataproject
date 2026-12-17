# step 1: cleans raw files into flights, airports and carriers csv files
import json
import os
import time
import zipfile

import pandas as pd

start = time.perf_counter()
os.makedirs("data/clean", exist_ok=True)
os.makedirs("data/quarantine", exist_ok=True)
os.makedirs("logs", exist_ok=True)

# 14 columns i need, renamed to shorter names
COLS = {
    "FlightDate": "flight_date", "Reporting_Airline": "carrier",
    "Flight_Number_Reporting_Airline": "flight_number",
    "Origin": "origin", "OriginCityName": "origin_city", "OriginState": "origin_state",
    "Dest": "dest", "DestCityName": "dest_city", "DestState": "dest_state",
    "CRSDepTime": "crs_dep_time", "DepDelay": "dep_delay", "ArrDelay": "arr_delay",
    "Cancelled": "cancelled", "Distance": "distance",
}
KEY = ["flight_date", "carrier", "flight_number", "origin", "dest"]

# read flights from zip
with zipfile.ZipFile("data/raw/nycflights13_2013.zip") as z:
    with z.open("nycflights13_2013.csv") as f:
        df = pd.read_csv(f, usecols=list(COLS), low_memory=False)
df = df.rename(columns=COLS)
df["flight_date"] = pd.to_datetime(df["flight_date"], errors="coerce").dt.strftime("%Y-%m-%d")

# rows missing key fields or with bad airport codes go to quarantine
bad_code = r"[A-Z0-9]{3}"
bad = (df[KEY].isna().any(axis=1)
       | ~df["origin"].astype(str).str.fullmatch(bad_code)
       | ~df["dest"].astype(str).str.fullmatch(bad_code))
df[bad].to_csv("data/quarantine/flights_rejected.csv", index=False)
df = df[~bad].copy()

df["flight_number"] = df["flight_number"].astype(int)
df["cancelled"] = df["cancelled"].fillna(0).astype(int)
df.insert(0, "flight_id", range(1, len(df) + 1))

# airports: every origin and destination code, plus name and location from openflights
names = ["iata", "city", "state"]
origins = df[["origin", "origin_city", "origin_state"]].set_axis(names, axis=1)
dests = df[["dest", "dest_city", "dest_state"]].set_axis(names, axis=1)
airports = pd.concat([origins, dests]).drop_duplicates("iata").sort_values("iata")

openflights = pd.read_csv("data/raw/airports.dat", header=None, na_values="\\N",
                          usecols=[1, 4, 6, 7], names=["name", "iata", "lat", "lon"])
openflights = openflights.dropna(subset=["iata"]).drop_duplicates("iata")
airports = airports.merge(openflights, on="iata", how="left")
airports = airports[["iata", "name", "city", "state", "lat", "lon"]]

# carriers: airline list from convert_nyc.py, unknown codes just use code as name
carriers = pd.read_csv("src/carriers.csv")
missing = sorted(set(df["carrier"]) - set(carriers["code"]))
if missing:
    carriers = pd.concat([carriers, pd.DataFrame({"code": missing, "name": missing})])

# city and state live in airports table now, so drop them from flights
flights = df.drop(columns=["origin_city", "origin_state", "dest_city", "dest_state"])
flights.to_csv("data/clean/flights.csv", index=False)
airports.to_csv("data/clean/airports.csv", index=False)
carriers.to_csv("data/clean/carriers.csv", index=False)

report = {
    "flights_loaded": len(flights),
    "flights_rejected": int(bad.sum()),
    "airports": len(airports),
    "airports_without_name": int(airports["name"].isna().sum()),
    "carriers": len(carriers),
    "seconds": round(time.perf_counter() - start, 2),
}
with open("logs/prepare_report.json", "w") as f:
    json.dump(report, f, indent=2)
print(json.dumps(report, indent=2))
