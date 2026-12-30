import streamlit as st

st.set_page_config(page_title="ER Wait-Time Optimizer", page_icon="🏥", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; max-width: 1150px;}
.hero {background: linear-gradient(135deg, #3498db 0%, #5DADE2 55%, #A0D2EB 100%);
  border-radius: 28px; padding: 70px 52px; color: #fff;
  box-shadow: 0 14px 34px rgba(52,152,219,.35); margin-bottom: 26px;}
.hero h1 {font-size: 3.2rem; line-height:1.15; margin:0 0 12px 0; color:#fff;}
.hero p {font-size: 1.2rem; margin:0; color:#fff; opacity:.95;}
.stat {background:#fff; border-radius:20px; padding:22px 24px; text-align:center;
  box-shadow: 0 6px 18px rgba(52,152,219,.18); border-top:5px solid #3498db;}
.stat .v {font-size:2.2rem; font-weight:800; color:#3498db;}
.stat .l {font-size:.95rem; color:#494D5F;}
.sec {font-size:1.5rem; font-weight:700; color:#22243A; margin:30px 0 14px 0;}
.card {background:#fff; border-radius:20px; padding:22px 22px 12px 22px;
  box-shadow: 0 6px 18px rgba(52,152,219,.15); min-height:132px; border-left:6px solid #A0D2EB;}
.card .i {font-size:1.8rem;}
.card h4 {margin:6px 0 6px 0; color:#22243A;}
.card p {color:#494D5F; font-size:.93rem; margin:0 0 8px 0;}
.foot {text-align:center; color:#494D5F; margin-top:34px; font-size:.9rem;}
.result {border-radius:26px; padding:34px 20px; text-align:center; color:#fff;
  box-shadow: 0 12px 30px rgba(0,0,0,.14); margin:10px 0 18px 0;}
.result .big {font-size:4.2rem; font-weight:800; line-height:1.05;}
.result .sub {font-size:1.15rem; opacity:.95;}
.result .pill {display:inline-block; margin-top:14px; background:rgba(255,255,255,.25);
  padding:7px 20px; border-radius:999px; font-weight:700; letter-spacing:.5px;}
.bar {background:#fff; border-radius:999px; height:16px; overflow:hidden;
  box-shadow: inset 0 1px 4px rgba(0,0,0,.12);}
.bar > div {height:100%; border-radius:999px;}
[data-testid="stPlotlyChart"] {background:#FFFFFF; border-radius:18px; padding:14px;
  box-shadow: 0 6px 18px rgba(52,152,219,.12);}
</style>
""", unsafe_allow_html=True)

pages = {
    "": [st.Page("home.py", title="Home", icon="🏠", default=True)],
    "Analysis": [
        st.Page("pages/2_Heatmap.py", title="Busy-Hours Heatmap", url_path="heatmap", icon="🔥"),
        st.Page("pages/3_Staff_Analysis.py", title="Staff Analysis", url_path="staff", icon="👨‍⚕️"),
    ],
    "Predict & Plan": [
        st.Page("pages/4_ML_Predictor.py", title="Wait-Time Predictor", url_path="predictor", icon="🤖"),
        st.Page("pages/5_Staff_Simulator.py", title="Staff Simulator", url_path="simulator", icon="🎛️"),
        st.Page("pages/8_Admin.py", title="Admin", url_path="admin", icon="🔐"),
    ],
    "Emergency": [st.Page("pages/9_Emergency_Alerts.py", title="Emergency Alerts", url_path="alerts", icon="🚨")],
    "Patients": [st.Page("pages/10_Best_Time_to_Visit.py", title="Best Time to Visit", url_path="besttime", icon="🕒")],
}
st.navigation(pages).run()
