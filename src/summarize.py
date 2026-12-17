# step 4: turns results into csv tables and bar chart (figure 7 in my report)
import json

import matplotlib
matplotlib.use("Agg")  # no screen on vm, so save chart straight to file
import matplotlib.pyplot as plt
import pandas as pd

# load time and storage size for each model
loads = pd.DataFrame([json.loads(line) for line in open("logs/load_results.jsonl")])
loads.to_csv("results/load_and_size.csv", index=False)
print("Load time and storage size per model:\n", loads.to_string(index=False), "\n")

# median ms with queries as rows and models as columns
times = pd.read_csv("results/query_times.csv")
wide = times.pivot(index="query", columns="model", values="median_ms")
wide.to_csv("results/query_times_wide.csv")
print("Median query time (ms):\n", wide.to_string(), "\n")

# bar chart with log scale since times go from under 1 ms to over 300 ms
wide = wide[["postgres_normalized", "mongo_A_flight_docs", "mongo_B_airport_day_docs"]]
wide.columns = ["PostgreSQL", "MongoDB A (per flight)", "MongoDB B (per airport-day)"]
wide.index = ["Q1\nlookup", "Q2\none-to-many", "Q3\nnested filter", "Q4\naggregate", "Q5\nrename"]
ax = wide.plot.bar(figsize=(8, 4), logy=True, rot=0)
ax.set_xlabel("")
ax.set_ylabel("median time (ms, log scale)")
ax.set_title("Median query time by model")
plt.tight_layout()
plt.savefig("results/query_times.png", dpi=200)
print("Saved results/query_times.png, results/query_times_wide.csv, results/load_and_size.csv")
