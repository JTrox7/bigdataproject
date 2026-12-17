#!/usr/bin/env bash
# downloads airport names and builds flight file, then locks raw files
set -euo pipefail
mkdir -p data/raw logs results

# airport names from openflights
[ -f data/raw/airports.dat ] || wget -q --tries=3 -O data/raw/airports.dat \
  "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat"

# nyc flights from 2013 (bts site would not connect, so using nycflights13 package)
[ -f data/raw/nycflights13_2013.zip ] || python src/convert_nyc.py

# checksums so i can prove raw files never changed
sha256sum data/raw/* > logs/raw_SHA256SUMS.txt
chmod 444 data/raw/*
ls -lh data/raw
