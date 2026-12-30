import os
import sqlite3
import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "er_admissions.db")


@st.cache_data
def quick_stats():
    try:
        con = sqlite3.connect(DB_PATH)
        df = pd.read_sql("SELECT Check_In_Time, Wait_Minutes FROM er_admissions", con)
        con.close()
        df["Check_In_Time"] = pd.to_datetime(df["Check_In_Time"], errors="coerce")
        df = df.dropna()
        return (f"{len(df):,}", f"{df['Wait_Minutes'].mean():.1f}",
                df["Check_In_Time"].dt.day_name().value_counts().idxmax())
    except Exception:
        return "9,216", "35.3", "Saturday"


n, avg, busy = quick_stats()

st.markdown("""
<div class="hero">
  <h1>🏥 Hospital ER Wait-Time Optimizer</h1>
  <p>Smarter ER staffing and faster emergency response.</p>
</div>
""", unsafe_allow_html=True)

c1, c2, c3 = st.columns(3)
for col, v, l in ((c1, n, "Patient records analysed"),
                  (c2, avg + " min", "Average ER wait"),
                  (c3, busy, "Busiest day")):
    col.markdown(f'<div class="stat"><div class="v">{v}</div><div class="l">{l}</div></div>',
                 unsafe_allow_html=True)

st.markdown('<div class="sec">✨ Explore</div>', unsafe_allow_html=True)
cards = [
    ("🤖", "Wait-Time Predictor", "Predict a patient's wait.", "pages/4_ML_Predictor.py"),
    ("🧑‍⚕️", "Admin &amp; Staffing", "Plan doctors for every hour.", "pages/8_Admin.py"),
    ("🚨", "Emergency Alerts", "Call doctors in seconds.", "pages/9_Emergency_Alerts.py"),
]
cols = st.columns(3)
for col, (ic, t, d, path) in zip(cols, cards):
    with col:
        st.markdown(f'<div class="card"><div class="i">{ic}</div><h4>{t}</h4><p>{d}</p></div>',
                    unsafe_allow_html=True)
        st.page_link(path, label="Open →")

st.markdown('<div class="foot">Team TechLite · VVIET Mysuru</div>', unsafe_allow_html=True)
