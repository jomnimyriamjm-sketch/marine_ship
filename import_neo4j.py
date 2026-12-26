"""Load the MARÉE graph into the Neo4j database named in .env (Desktop or Aura).

Usage:  python import_neo4j.py           (empty database, or already loaded by this script)
        python import_neo4j.py --reset   (DELETES everything in the database first)
"""
import csv
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")
DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")
if not all([URI, USERNAME, PASSWORD]):
    sys.exit("Missing Neo4j credentials. Check your .env file.")

# 1. Read the Cypher script and make it read rows from Python instead of file:///
text = (BASE_DIR / "load_graph.cypher").read_text(encoding="utf-8")
text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("//"))
text = text.replace("LOAD CSV WITH HEADERS FROM 'file:///'+z.file AS row",
                    "UNWIND $files[z.file] AS row")
text = re.sub(r"LOAD CSV WITH HEADERS FROM 'file:///([\w.]+)' AS row",
              r"UNWIND $files['\1'] AS row", text)
statements = [s.strip() for s in text.split(";") if s.strip()]

# 2. Read every CSV the script needs (searched anywhere under data/)
names = set(re.findall(r"[\w]+\.csv", text))
files, missing = {}, []
for name in sorted(names):
    path = next((BASE_DIR / "data").rglob(name), None)
    if path is None:
        missing.append(name)
        continue
    with open(path, encoding="utf-8-sig", newline="") as f:
        files[name] = list(csv.DictReader(f))
if missing:
    sys.exit("Missing files in the data folder:\n  " + "\n  ".join(missing))

# 3. Run the statements
with GraphDatabase.driver(URI, auth=(USERNAME, PASSWORD)) as driver:
    driver.verify_connectivity()
    with driver.session(database=DATABASE) as session:
        total = session.run("MATCH (n) RETURN count(n) AS n").single()["n"]
        loaded = session.run(
            "MATCH (s:Scenario) WHERE s.max_wave_m IS NOT NULL RETURN count(s) AS n"
        ).single()["n"]

        if "--reset" in sys.argv:
            session.run("MATCH (n) DETACH DELETE n").consume()
            print(f"Deleted {total} existing nodes.")
        elif total and not loaded:
            sys.exit("This database holds other data. Run again with --reset to DELETE it.")

        for number, statement in enumerate(statements, 1):
            session.run(statement, files=files).consume()
            print(f"Statement {number}/{len(statements)} done")

        nodes = session.run("MATCH (n) RETURN count(n) AS n").single()["n"]
        rels = session.run("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]

print(f"\nGraph ready: {nodes} nodes (expected 33), {rels} relationships (expected 66).")