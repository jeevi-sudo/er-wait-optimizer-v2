import os
import sqlite3

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Best Time to Visit", layout="wide")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "er_admissions.db")


@st.cache_data
def load():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT Check_In_Time, Wait_Minutes FROM er_admissions", con)
    con.close()
    df["Check_In_Time"] = pd.to_datetime(df["Check_In_Time"], errors="coerce")
    df = df.dropna()
    df["Hour"] = df["Check_In_Time"].dt.hour
    df["Day"] = df["Check_In_Time"].dt.day_name()
    df["Date"] = df["Check_In_Time"].dt.date
    return df


@st.cache_data
def hourly_table(df):
    dates = sorted(df["Date"].unique())
    grid = pd.MultiIndex.from_product([dates, range(24)], names=["Date", "Hour"]).to_frame(index=False)
    cnt = df.groupby(["Date", "Hour"]).size().rename("n").reset_index()
    grid = grid.merge(cnt, how="left", on=["Date", "Hour"]).fillna({"n": 0})
    grid["Day"] = pd.to_datetime(grid["Date"]).dt.day_name()
    load_ = grid.groupby(["Day", "Hour"])["n"].mean().rename("Patients per hour")
    peak = grid.groupby(["Day", "Hour"])["n"].quantile(0.9).rename("Busy-day patients")
    wait = df.groupby(["Day", "Hour"])["Wait_Minutes"].mean().rename("Avg wait")
    return pd.concat([load_, peak, wait], axis=1).reset_index()


df = load()
tbl = hourly_table(df)

st.title("Best Time to Visit")
st.write("For non-urgent visits. **If it is an emergency, go to the hospital immediately.** "
         "Do not wait for a quiet hour.")

tab1, tab2 = st.tabs(["Quietest hours", "Surge warning"])

with tab1:
    day = st.selectbox("Which day?", DAYS, index=0)
    d = tbl[tbl["Day"] == day].copy()
    lo, hi = d["Patients per hour"].quantile([0.33, 0.66])
    d["Crowd"] = np.where(d["Patients per hour"] <= lo, "Quiet",
                          np.where(d["Patients per hour"] <= hi, "Moderate", "Busy"))
    fig = px.bar(d, x="Hour", y="Patients per hour", color="Crowd",
                 color_discrete_map={"Quiet": "#2e9e5b", "Moderate": "#f0b429", "Busy": "#d64545"},
                 category_orders={"Crowd": ["Quiet", "Moderate", "Busy"]})
    fig.update_layout(legend=dict(orientation="h", y=1.12, x=0, title_text=""),
                      paper_bgcolor="white", plot_bgcolor="white")
    st.plotly_chart(fig)
    best = d.sort_values(["Patients per hour", "Avg wait"]).head(3)
    st.subheader("Best 3 hours on " + day)
    for _, r in best.iterrows():
        st.success(f"{int(r['Hour']):02d}:00  |  about {r['Patients per hour']:.1f} patients per hour  |  "
                   f"average wait {r['Avg wait']:.1f} min")
    worst = d.sort_values("Patients per hour", ascending=False).head(3)
    st.subheader("Busiest 3 hours")
    for _, r in worst.iterrows():
        st.error(f"{int(r['Hour']):02d}:00  |  about {r['Patients per hour']:.1f} patients per hour")

with tab2:
    st.write("A surge hour is one where patient volume on a busy day is high **and** "
             "the average wait is above normal. Hospitals can add staff before these hours.")
    day2 = st.selectbox("Which day?", DAYS, index=5, key="surge_day")
    s = tbl[tbl["Day"] == day2].copy()
    vol_cut = tbl["Busy-day patients"].quantile(0.75)
    wait_cut = df["Wait_Minutes"].mean()

    def level(r):
        v = r["Busy-day patients"] >= vol_cut
        w = r["Avg wait"] > wait_cut
        return "SURGE" if (v and w) else ("Watch" if (v or w) else "Normal")

    s["Status"] = s.apply(level, axis=1)
    fig2 = px.scatter(s, x="Hour", y="Busy-day patients", color="Status", size="Avg wait",
                      color_discrete_map={"SURGE": "#d64545", "Watch": "#f0b429", "Normal": "#2e9e5b"})
    st.plotly_chart(fig2)
    surge = s[s["Status"] == "SURGE"]
    if surge.empty:
        st.success("No surge hours expected on " + day2 + ".")
    else:
        hrs = ", ".join(f"{int(h):02d}:00" for h in surge["Hour"])
        st.error(f"Surge warning for {day2}: {hrs}. Add doctors in these hours.")
    st.caption("Based on historical averages from the dataset. It is a statistical estimate, "
               "not a guarantee.")
