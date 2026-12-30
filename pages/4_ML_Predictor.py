import os
import pickle
import sqlite3
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


@st.cache_resource
def load_models():
    lr = pickle.load(open(os.path.join(ROOT, "wait_model.pkl"), "rb"))
    rf = pickle.load(open(os.path.join(ROOT, "risk_model.pkl"), "rb"))
    return lr, rf


@st.cache_data
def avg_wait():
    try:
        con = sqlite3.connect(os.path.join(ROOT, "er_admissions.db"))
        v = pd.read_sql("SELECT AVG(Wait_Minutes) AS a FROM er_admissions", con)["a"][0]
        con.close()
        return float(v)
    except Exception:
        return 35.3


lr_model, rf_model = load_models()
AVG = avg_wait()
COLS = ["Hour_Of_Day", "Day_Num", "Triage_Score", "Age"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TRIAGE = {1: "1 · Life-threatening", 2: "2 · Very urgent", 3: "3 · Urgent",
          4: "4 · Minor", 5: "5 · Non-urgent"}


def predict(h, d, t, a):
    x = pd.DataFrame([[h, d, t, a]], columns=COLS)
    return max(0.0, float(lr_model.predict(x)[0])), int(rf_model.predict(x)[0])


st.title("🤖 Wait-Time Predictor")
st.caption("Pick a situation and see the expected wait.")

c1, c2, c3, c4 = st.columns(4)
day = c1.selectbox("Day", DAYS, index=4)
hour = c2.selectbox("Hour", list(range(24)), index=22, format_func=lambda h: f"{h:02d}:00")
triage = c3.selectbox("Severity", list(TRIAGE), format_func=lambda t: TRIAGE[t], index=1)
age = c4.slider("Age", 1, 100, 45)

wait, risk = predict(hour, DAYS.index(day), triage, age)
diff = wait - AVG
high = risk == 1
bg = "linear-gradient(135deg,#E0566B,#F28B82)" if high else "linear-gradient(135deg,#3FAE8C,#7CD3B5)"
label = "HIGH RISK" if high else "LOW RISK"
note = f"{abs(diff):.1f} min {'above' if diff > 0 else 'below'} the average ({AVG:.1f} min)"

st.markdown(f"""
<div class="result" style="background:{bg};">
  <div class="sub">Expected wait</div>
  <div class="big">{wait:.0f} min</div>
  <div class="sub">{note}</div>
  <div class="pill">{label}</div>
</div>
""", unsafe_allow_html=True)

pct = min(100, wait / 60 * 100)
st.markdown(f"""
<div class="bar"><div style="width:{pct:.0f}%; background:{'#E0566B' if high else '#3FAE8C'};"></div></div>
<div style="display:flex; justify-content:space-between; color:#494D5F; font-size:.85rem; margin-top:4px;">
<span>0 min</span><span>60 min</span></div>
""", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["By severity", "By hour of day"])
with tab1:
    xs = list(TRIAGE)
    ys = [predict(hour, DAYS.index(day), t, age)[0] for t in xs]
    fig = go.Figure(go.Bar(x=[TRIAGE[t] for t in xs], y=ys,
                           marker_color=["#3498db" if t == triage else "#AED6F1" for t in xs],
                           text=[f"{v:.0f}" for v in ys], textposition="outside"))
    fig.add_hline(y=AVG, line_dash="dash", line_color="#494D5F")
    fig.update_layout(height=340, plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#22243A"), margin=dict(t=20, b=20),
                      yaxis_title="Predicted wait (min)", showlegend=False)
    st.plotly_chart(fig)
with tab2:
    hs = list(range(24))
    ys = [predict(h, DAYS.index(day), triage, age)[0] for h in hs]
    fig = go.Figure(go.Scatter(x=[f"{h:02d}:00" for h in hs], y=ys, mode="lines+markers",
                               line=dict(color="#3498db", width=3)))
    fig.add_hline(y=AVG, line_dash="dash", line_color="#494D5F")
    fig.update_layout(height=340, plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#22243A"), margin=dict(t=20, b=20),
                      yaxis_title="Predicted wait (min)", showlegend=False)
    st.plotly_chart(fig)

st.caption("Linear Regression for wait time and a Random Forest for the risk label, trained on 9,216 records. Dashed line = overall average.")
