# turns nycflights13 package into zip file with bts column names
import zipfile

import pandas as pd
from nycflights13 import airlines, flights as f

# city names come from openflights airports file
airports = pd.read_csv("data/raw/airports.dat", header=None, na_values="\\N",
                       usecols=[2, 4], names=["city", "iata"])
city = airports.dropna().drop_duplicates("iata").set_index("iata")["city"]

dates = pd.to_datetime(dict(year=f.year, month=f.month, day=f.day))

out = pd.DataFrame({
    "FlightDate": dates.dt.strftime("%Y-%m-%d"),
    "Reporting_Airline": f.carrier,
    "Flight_Number_Reporting_Airline": f.flight,
    "Origin": f.origin,
    "OriginCityName": f.origin.map(city),
    "OriginState": None,  # nycflights13 has no state field
    "Dest": f.dest,
    "DestCityName": f.dest.map(city),
    "DestState": None,
    "CRSDepTime": f.sched_dep_time,
    "DepDelay": f.dep_delay,
    "ArrDelay": f.arr_delay,
    "Cancelled": f.dep_time.isna().astype(int),  # no departure time means flight got cancelled
    "Distance": f.distance,
})

with zipfile.ZipFile("data/raw/nycflights13_2013.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("nycflights13_2013.csv", out.to_csv(index=False))

# airline names for 2013
airlines.rename(columns={"carrier": "code"}).to_csv("src/carriers.csv", index=False)
print(len(out), "flights written")
