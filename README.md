# Relational vs Document Models for US Flight Data

I535 final project, Data Modeling module. Jordon Troxell.

I stored all 336,776 flights that left New York City (JFK, LGA, EWR) in 2013 three different ways on one Jetstream2 VM, then ran same 5 queries on each one.

| Model | Database | Shape |
| --- | --- | --- |
| Relational | PostgreSQL | 3 normalized tables: carriers, airports, flights |
| Model A | MongoDB `flights_embedded` | 1 document per flight, airline and airports copied inside |
| Model B | MongoDB `airport_days` | 1 document per airport per day, flights nested in list |

Queries: Q1 point lookup, Q2 one-to-many, Q3 filter on nested data, Q4 aggregate, Q5 airport rename.

## Data
- Flights: nycflights13 package (BTS on-time data, 2013), CC0. BTS website would not connect from my VM, so `src/convert_nyc.py` builds flight file from this package instead.
- Airport names: OpenFlights `airports.dat`, Open Database License.
- Airline names: `src/carriers.csv`, 16 airlines from nycflights13.
- No personal data. Rows missing key fields go to `data/quarantine/`.

## Files
| File | What it does |
| --- | --- |
| `setup_databases.sh` | installs PostgreSQL and MongoDB, makes database user with no admin rights |
| `get_data.sh` | downloads airport names, builds flight file, saves checksums, makes raw files read-only |
| `src/prepare.py` | cleans data into flights, airports and carriers files |
| `src/load_postgres.py` | loads 3 normalized tables and indexes |
| `src/load_mongo.py` | loads Model A and Model B |
| `src/run_queries.py` | runs 5 queries on all 3 models (1 warm-up + 5 timed runs), checks answers match |
| `src/summarize.py` | makes result tables and bar chart |
| `run_all.sh` | runs every step in order |

## Setup (Ubuntu 22.04 or 24.04)
    sudo apt install -y python3-venv git wget
    git clone https://github.com/JTrox7/flights-models.git && cd flights-models
    bash setup_databases.sh
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    bash get_data.sh

## Run
    bash run_all.sh

Results go to `results/` (csv tables and `query_times.png`) and full output goes to `logs/run_all.txt`.

## Teardown
Copy `results/` and `logs/` off VM, then delete instance in Exosphere.
