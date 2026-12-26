import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from neo4j import GraphDatabase

# ---------------- 1. CONFIGURATION ----------------
st.set_page_config(page_title="MARÉE | Maritime Intelligence", page_icon="⚓",
                   layout="wide", initial_sidebar_state="expanded")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
load_dotenv(BASE_DIR / ".env", override=True)

PINK, DARK_PINK, NAVY = "#E9A3C9", "#C96A9E", "#253568"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background-color: #FFF8FB; color: #29324D; }
[data-testid="stSidebar"] { background: #253568; }
[data-testid="stSidebar"] * { color: white !important; }
.main-title { font-size: 35px; font-weight: 800; color: #253568; letter-spacing: -1px; }
.subtitle { color: #8A8290; font-size: 14px; }
.eyebrow { color: #C96A9E; font-size: 12px; font-weight: 800; letter-spacing: 2px; }
div[data-testid="stMetric"] { background: white; border: 1px solid #F1DCE8; padding: 14px; border-radius: 14px; }
h1, h2, h3 { color: #253568; }
</style>
""", unsafe_allow_html=True)

# ---------------- 2. DATA ----------------
PORT_FILES = {
    "Rotterdam": "weather_rotterdam.csv", "Antwerp": "weather_anterweb.csv",
    "Halifax": "weather_halifax.csv", "Montreal": "weather_montreal.csv",
    "New York": "weather_newyork.csv", "Baltimore": "weather_baltimore.csv",
}
ROUTE_FILES = {
    "Rotterdam → Antwerp": {"Midpoint": "weather_rotterdam_antarwerp.csv"},
    "Antwerp → Halifax": {"Node 1": "noeud1_antwerp_halifax_combined.csv",
                          "Node 2": "noeud2_antwerp_halifax_combined.csv"},
    "Halifax → Montreal": {"Node 1": "noeud1_montreal_halifax_combined.csv",
                           "Node 2": "noeud2_montreal_halifax_combined.csv"},
    "Montreal → New York": {"Node 1": "noeud1_montreal_newyork_combined.csv",
                            "Node 2": "noeud2_montreal_newyork_combined.csv"},
    "New York → Baltimore": {"Midpoint": "newyork_baltimore_combined.csv"},
}
WIND, WAVE, VIS, TEMP = ("wind_speed_180m (km/h)", "wave_height (m)",
                         "visibility (m)", "temperature_2m (°C)")


@st.cache_data
def load_csv(filename):
    path = next(DATA_DIR.rglob(filename), None)
    if path is None:
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig")


fuel_data = load_csv("fuel_emissions.csv")
cargo_data = load_csv("cargo_specifications_coal_wheat.csv")


def parameter(name, default):
    if fuel_data.empty:
        return default
    row = fuel_data[fuel_data["Parameter"].str.strip().str.lower() == name.lower()]
    return default if row.empty else float(row.iloc[0]["Value"])


fuel_price = parameter("Fuel price", 847.5)
co2_factor = parameter("CO2 emission factor", 3.151)
FUEL_PER_DAY = 20.9  # from ship.csv; same value as the graph


def average(df, column):
    if column not in df.columns:
        return None
    value = pd.to_numeric(df[column], errors="coerce").mean()
    return None if pd.isna(value) else value


def show(container, label, value, unit, digits=1):
    text = "Not available" if value is None else f"{value:,.{digits}f} {unit}"
    container.metric(label, text)


def line_chart(df, column, title, key):
    if column not in df.columns or pd.to_numeric(df[column], errors="coerce").isna().all():
        st.info(f"No data for {column}.")
        return
    fig = px.line(df, x="time", y=column, title=title, color_discrete_sequence=[DARK_PINK])
    st.plotly_chart(fig, use_container_width=True, key=key)


def weather_cards(df):
    a, b, c, d = st.columns(4)
    show(a, "Average temperature", average(df, TEMP), "°C")
    show(b, "Average wind", average(df, WIND), "km/h")
    show(c, "Average visibility", average(df, VIS), "m", 0)
    show(d, "Average wave height", average(df, WAVE), "m", 2)


# ---------------- 3. NEO4J ----------------
@st.cache_resource
def get_driver():
    """Errors are raised, not returned, so a failed connection is never cached."""
    values = [os.getenv(k) for k in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD")]
    if not all(values):
        raise ValueError("NEO4J_URI, NEO4J_USERNAME or NEO4J_PASSWORD is empty in .env")
    driver = GraphDatabase.driver(values[0], auth=(values[1], values[2]))
    driver.verify_connectivity()
    return driver


def run_query(query, **params):
    with get_driver().session(database=os.getenv("NEO4J_DATABASE", "neo4j")) as session:
        return session.run(query, **params).data()


# ---------------- 4. SIDEBAR AND HEADER ----------------
with st.sidebar:
    st.markdown("<h1>⚓ MARÉE</h1>", unsafe_allow_html=True)
    st.caption("MARITIME INTELLIGENCE PLATFORM")
    st.divider()
    page = st.radio("NAVIGATION", ["Overview", "Ship & Cargo", "Route Explorer",
                                   "Weather Intelligence", "Optimization",
                                   "Neo4j Knowledge Graph",
                                   "Speed & Carbon Lab", "WW2 Convoy Mode"])
    st.divider()
    st.caption("Research prototype · Python & Neo4j")

st.markdown('<p class="eyebrow">MARITIME OPERATIONS PLATFORM</p>', unsafe_allow_html=True)
st.markdown('<div class="main-title">Welcome aboard.</div>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Navigate smarter. Optimize better. Sail safer.</p>',
            unsafe_allow_html=True)

# ---------------- 5. PAGES ----------------
if page == "Overview":
    st.subheader("Voyage overview")
    a, b, c = st.columns(3)
    a.metric("Fuel price", f"${fuel_price:,.2f} / t")
    b.metric("Fuel consumption", f"{FUEL_PER_DAY} t / day")
    c.metric("CO₂ factor", f"{co2_factor:.3f} t / t fuel")

    st.markdown("### Maritime network")
    ports = pd.DataFrame({
        "Port": list(PORT_FILES),
        "Latitude": [51.92, 51.22, 44.65, 45.50, 40.71, 39.29],
        "Longitude": [4.48, 4.40, -63.57, -73.57, -74.01, -76.61],
    })
    fig = px.scatter_geo(ports, lat="Latitude", lon="Longitude", text="Port",
                         projection="natural earth")
    fig.update_traces(marker=dict(size=12, color=DARK_PINK))
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Voyage fuel calculator")
    hours = st.number_input("Sailing duration (hours)", 1.0, 10000.0, 48.0)
    fuel_used = hours * FUEL_PER_DAY / 24
    a, b, c = st.columns(3)
    a.metric("Estimated fuel", f"{fuel_used:,.2f} t")
    b.metric("Estimated fuel cost", f"${fuel_used * fuel_price:,.2f}")
    c.metric("Estimated CO₂", f"{fuel_used * co2_factor:,.2f} t")

elif page == "Ship & Cargo":
    st.subheader("Ship and cargo intelligence")
    st.markdown("**MV Atlantic Trader** · Handysize bulk carrier · 32,000 DWT · "
                "draft 9.3 m · design speed 14 knots")
    if cargo_data.empty:
        st.warning("Cargo dataset not found.")
    else:
        st.dataframe(cargo_data, use_container_width=True, hide_index=True)
        name = st.selectbox("Select cargo", cargo_data["Cargo type"])
        cargo = cargo_data[cargo_data["Cargo type"] == name].iloc[0]
        a, b, c = st.columns(3)
        a.metric("Maximum roll", f"{cargo['Maximum acceptable roll (degrees)']}°")
        b.metric("Maximum pitch", f"{cargo['Maximum acceptable pitch (degrees)']}°")
        c.metric("Maximum wave height", f"{cargo['Maximum wave height threshold (metres)']} m")

elif page == "Route Explorer":
    st.subheader("Route explorer")
    route = st.selectbox("Select a route", list(ROUTE_FILES))
    for point, filename in ROUTE_FILES[route].items():
        st.markdown(f"### {point}")
        df = load_csv(filename)
        if df.empty:
            st.warning(f"Missing file: {filename}")
            continue
        weather_cards(df)
        line_chart(df, WIND, "Hourly wind speed", key=f"route-{filename}")

elif page == "Weather Intelligence":
    st.subheader("Weather intelligence")
    port = st.selectbox("Select port", list(PORT_FILES))
    df = load_csv(PORT_FILES[port])
    if df.empty:
        st.warning("No data available for this port.")
    else:
        weather_cards(df)
        column = st.selectbox("Weather parameter", [c for c in df.columns if c != "time"])
        line_chart(df, column, f"{column} over time", key="port-chart")
        st.dataframe(df, use_container_width=True, hide_index=True)

elif page == "Optimization":
    st.subheader("Exposure along each route")
    st.write("Compares points along the voyage. These are not alternative routes, "
             "so no route is recommended.")
    cargo_name = st.selectbox("Cargo", ["Coal", "Wheat"])
    limit = 4.0 if cargo_name == "Coal" else 3.0
    rows = []
    for route, points in ROUTE_FILES.items():
        for point, filename in points.items():
            df = load_csv(filename)
            waves = pd.to_numeric(df.get(WAVE, pd.Series(dtype=float)),
                                  errors="coerce").dropna()
            rows.append({
                "Route": route, "Point": point,
                "Average wind (km/h)": average(df, WIND),
                "Max wave (m)": None if waves.empty else waves.max(),
                "Hours above limit (%)": None if waves.empty else 100 * (waves > limit).mean(),
                "Wave data hours": len(waves),
            })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption(f"Wave limit for {cargo_name}: {limit} m. Empty cells mean no data, not safe.")

elif page == "Speed & Carbon Lab":
    st.subheader("What if we slow down?")
    speed = st.slider("Sailing speed (knots)", 9.0, 14.0, 12.0, 0.5)
    a, b = st.columns(2)
    mgo = a.number_input("Low-sulphur MGO price (USD/t): enter a current quote", 0.0, value=1100.0)
    eua = b.number_input("EU carbon price (USD/t CO₂): enter a current quote", 0.0, value=90.0)
    total_nm, eu_nm, ocean_nm = 5792.5, 90.1, 2766.5

    def voyage(v):
        days = total_nm / v / 24
        fuel = days * FUEL_PER_DAY * (v / 14) ** 3
        eca = (total_nm - ocean_nm) / total_nm
        fuel_cost = fuel * (eca * mgo + (1 - eca) * fuel_price)
        ets = fuel * co2_factor * (eu_nm + 0.5 * ocean_nm) / total_nm * eua
        return {"Speed": v, "Days": days, "Fuel (t)": fuel, "CO₂ (t)": fuel * co2_factor,
                "Fuel cost": fuel_cost, "ETS cost": ets, "Total cost": fuel_cost + ets}

    now, base = voyage(speed), voyage(14.0)
    cols = st.columns(4)
    for col, key in zip(cols, ["Days", "Fuel (t)", "CO₂ (t)", "Total cost"]):
        col.metric(key, f"{now[key]:,.1f}", f"{now[key] - base[key]:+,.1f} vs 14 kn",
                   delta_color="inverse")
    table = pd.DataFrame([voyage(9 + i * 0.5) for i in range(11)])
    st.plotly_chart(px.line(table, x="Speed", y=["Fuel cost", "ETS cost", "Total cost"],
                            markers=True), use_container_width=True)
    st.caption("Estimates: cube-law fuel curve; coastal legs counted as fully inside emission "
               "control areas; port time, charter cost and auxiliary engines excluded.")

elif page == "WW2 Convoy Mode":
    st.subheader("Atlantic convoy, 1939–1945")
    st.caption("History briefing plus a game. The threat score is invented for play, "
               "not a historical loss probability.")
    years = {
        1939: (2, "HX convoys start sailing from Halifax to Britain in September."),
        1940: (4, "Germany occupies Antwerp. U-boats gain bases on the French coast."),
        1941: (4, "Escort cover expands, with Canadian escorts based in Newfoundland."),
        1942: (5, "U-boats strike off the US coast and in the Gulf of St. Lawrence."),
        1943: (4, "Spring crisis, then the turning point in May as the mid-Atlantic air gap closes."),
        1944: (2, "Antwerp is liberated; Allied cargo arrives there from late November."),
        1945: (1, "The war in Europe ends in May."),
    }
    year = st.select_slider("Year", list(years), value=1942)
    threat, story = years[year]
    st.info(story)
    ships = {"Slow convoy (7.5 kn)": 7.5, "Fast convoy (9 kn)": 9.0, "Liberty ship (11 kn)": 11.0}
    name = st.radio("Your ship", list(ships), horizontal=True)
    escort = st.checkbox("Naval escort", True)
    air = st.checkbox("Air cover", year >= 1943)
    days = 2766.5 / ships[name] / 24
    score = min(100, threat * days * 4 * (0.6 if escort else 1) * (0.7 if air else 1))
    a, b, c = st.columns(3)
    a.metric("Crossing time", f"{days:.1f} days")
    b.metric("Same distance today (14 kn)", f"{2766.5 / 14 / 24:.1f} days")
    c.metric("Game threat score", f"{score:.0f} / 100")
    st.progress(int(score))
    fig = px.line_geo(lat=[44.65, 47, 53, 50, 51.22], lon=[-63.57, -45, -30, -8, 4.40],
                      projection="natural earth")
    fig.update_traces(line=dict(color=NAVY, dash="dash", width=3))
    fig.update_geos(fitbounds="locations", showland=True, landcolor="#F8EDF3")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Schematic track. Real convoys mostly ended in British ports and often "
               "took longer, evasive routes.")

else:
    st.subheader("Knowledge graph intelligence")
    try:
        nodes = run_query("MATCH (n) RETURN count(n) AS n")[0]["n"]
        rels = run_query("MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]
    except Exception as error:
        st.error("Neo4j is not connected. Check .env and that the database is running.")
        st.code(str(error))
        st.stop()

    a, b = st.columns(2)
    a.metric("Total nodes", nodes)
    b.metric("Total relationships", rels)

    cargo_name = st.selectbox("Cargo scenario", ["Coal", "Wheat"])
    legs = pd.DataFrame(run_query("""
        MATCH (:Route)-[:HAS_LEG]->(l:Leg)-[r:IN_SCENARIO]->(:Scenario {name: $cargo})
        RETURN l.name AS leg, l.distance_nm AS distance_nm, l.fuel_t AS fuel_t,
               r.fuel_cost_usd AS cost_usd, r.co2_t AS co2_t, r.risk_probability AS risk,
               r.zones_with_data AS zones_with_data, r.zones_total AS zones_total
        ORDER BY l.seq
    """, cargo=cargo_name))
    if legs.empty:
        st.warning("No legs found. Run: python import_neo4j.py")
        st.stop()

    a, b, c = st.columns(3)
    a.metric("Voyage fuel", f"{legs['fuel_t'].sum():,.0f} t")
    b.metric("Fuel cost", f"${legs['cost_usd'].sum():,.0f}")
    c.metric("CO₂", f"{legs['co2_t'].sum():,.0f} t")
    st.dataframe(legs, use_container_width=True, hide_index=True)

    fig = px.bar(legs, x="leg", y="risk", title="Share of forecast hours above wave limit",
                 color_discrete_sequence=[DARK_PINK])
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Zones without wave data are not counted. A zero does not prove a leg is safe.")

    st.markdown("### Graph view")
    leg_name = st.selectbox("Select a leg", legs["leg"])
    edges = run_query("""
        MATCH (a)-[r]->(b)
        WHERE (a:Leg AND a.name = $leg) OR (b:Leg AND b.name = $leg)
        RETURN labels(a)[0] AS al, coalesce(a.name, a.id) AS an, type(r) AS rel,
               labels(b)[0] AS bl, coalesce(b.name, b.id) AS bn
        UNION
        MATCH (:Leg {name: $leg})-[:CROSSES]->(b:WeatherZone)<-[r:APPLIES_TO]-(a:Regulation)
        RETURN labels(a)[0] AS al, a.name AS an, type(r) AS rel,
               labels(b)[0] AS bl, b.id AS bn
    """, leg=leg_name)

    colors = {"Route": "#B7A4D9", "Leg": PINK, "Port": "#85B7C8",
              "WeatherZone": "#DCEBFA", "Regulation": "#E8B3A1", "Scenario": "#F6E3A1"}
    dot = ["digraph G {", "rankdir=LR;", 'node [shape=box, style="rounded,filled"];']
    for e in edges:
        source, target = f"{e['al']}: {e['an']}", f"{e['bl']}: {e['bn']}"
        dot.append(f'"{source}" [fillcolor="{colors.get(e["al"], "white")}"];')
        dot.append(f'"{target}" [fillcolor="{colors.get(e["bl"], "white")}"];')
        dot.append(f'"{source}" -> "{target}" [label="{e["rel"]}"];')
    dot.append("}")
    st.graphviz_chart("\n".join(dot), use_container_width=True)

# ---------------- 6. FOOTER ----------------
st.divider()
st.caption("MARÉE · Maritime Intelligence & Optimization · Research Project 2026")