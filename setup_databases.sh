#!/usr/bin/env bash
# installs postgresql and mongodb on ubuntu 22.04 or 24.04
set -euo pipefail

sudo apt-get update -q
sudo apt-get install -y -q postgresql gnupg curl

# mongodb 8.0 repo, picks right ubuntu version (jammy or noble)
curl -fsSL https://pgp.mongodb.com/server-8.0.asc | \
  sudo gpg --batch --yes -o /usr/share/keyrings/mongodb-server-8.0.gpg --dearmor
echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu $(lsb_release -cs)/mongodb-org/8.0 multiverse" | \
  sudo tee /etc/apt/sources.list.d/mongodb-org-8.0.list > /dev/null
sudo apt-get update -q
sudo apt-get install -y -q mongodb-org
sudo systemctl enable --now postgresql mongod

# my own postgres user with no admin rights, logs in locally with no password
sudo -u postgres createuser --no-superuser --no-createrole "$USER" 2>/dev/null || true
sudo -u postgres createdb -O "$USER" flights 2>/dev/null || true

# quick check that both databases respond
psql -d flights -c "SELECT current_user, version();"
mongosh --quiet --eval 'db.runCommand({ping: 1})'
