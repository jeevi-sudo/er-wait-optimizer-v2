import os
import sqlite3
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Admin", layout="wide")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HOURS = list(range(24))
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "er_admissions.db")


# ---------------------------------------------------------------- login
def admin_password():
    try:
        return st.secrets["ADMIN_PASSWORD"]
    except Exception:
        return "admin123"


if "is_admin" not in st.session_state:
    st.session_state["is_admin"] = False

if not st.session_state["is_admin"]:
    st.markdown("""
    <style>
    .login-hero {
        background: linear-gradient(135deg, #3498db 0%, #A0D2EB 100%);
        border-radius: 20px 20px 0 0;
        padding: 36px 28px 28px 28px;
        color: white;
        text-align: center;
        margin-top: 30px;
    }
    .login-hero h1 { color: white; font-size: 2.2rem; margin: 0 0 6px 0; padding: 0; }
    .login-hero p { color: #EBF5FB; margin: 0; font-size: 1rem; }
    .login-icon {
        width: 64px; height: 64px; border-radius: 50%;
        background: rgba(255,255,255,0.25); margin: 0 auto 14px auto;
        display: flex; align-items: center; justify-content: center; font-size: 30px;
    }
    div[data-testid="stForm"] {
        background: #FFFFFF; border: none; border-radius: 0 0 20px 20px;
        padding: 26px 28px 20px 28px; box-shadow: 0 12px 30px rgba(132, 88, 179, 0.25);
    }
    div[data-testid="stForm"] label p { color: #494D5F; font-weight: 600; }
    div[data-testid="stForm"] input { border-radius: 24px; }
    div[data-testid="stForm"] button {
        width: 100%; border-radius: 24px; background: #3498db; color: white;
        border: none; padding: 8px 0; font-weight: 700; letter-spacing: 1px;
    }
    div[data-testid="stForm"] button:hover { background: #6d44a0; color: white; }
    </style>
    """, unsafe_allow_html=True)
    left, mid, right = st.columns([1, 1.4, 1])
    with mid:
        st.markdown(
            '<div class="login-hero"><div class="login-icon">&#129657;</div>'
            '<h1>Welcome Back.</h1><p>Hospital ER Admin Login</p></div>',
            unsafe_allow_html=True)
        with st.form("login_form"):
            user = st.text_input("Username")
            pwd = st.text_input("Password", type="password")
            go = st.form_submit_button("LOGIN")
        if go:
            if user == "admin" and pwd == admin_password():
                st.session_state["is_admin"] = True
                st.rerun()
            else:
                st.error("Wrong username or password.")
        st.caption("Demo login: username admin, password admin123")
    st.stop()

with st.sidebar:
    if st.button("Logout"):
        st.session_state["is_admin"] = False
        st.rerun()


def registered_doctors():
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "er_alerts_v2.db")
    try:
        con = sqlite3.connect(path)
        n = con.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


# ---------------------------------------------------------------- data helpers
@st.cache_data
def load_project_data():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT Check_In_Time, Wait_Minutes FROM er_admissions", con)
    con.close()
    df["Check_In_Time"] = pd.to_datetime(df["Check_In_Time"], errors="coerce")
    return df.dropna()


def standardize(raw):
    """Accepts the Kaggle format or the cleaned format. Returns Check_In_Time, Wait_Minutes."""
    cols = {str(c).strip().lower(): c for c in raw.columns}

    def pick(*names):
        for n in names:
            if n in cols:
                return cols[n]
        return None

    c_time = pick("patient admission date", "check_in_time", "check in time",
                  "admission date", "date")
    c_wait = pick("patient waittime", "wait_minutes", "wait time", "waittime", "wait")
    if c_time is None or c_wait is None:
        raise ValueError("Could not find a date column and a wait-time column.")
    t = pd.to_datetime(raw[c_time], errors="coerce")
    if t.isna().mean() > 0.5:
        t = pd.to_datetime(raw[c_time], errors="coerce", dayfirst=True)
    out = pd.DataFrame({"Check_In_Time": t,
                        "Wait_Minutes": pd.to_numeric(raw[c_wait], errors="coerce")})
    out = out.dropna()
    out = out[out["Wait_Minutes"] >= 0]
    if len(out) < 20:
        raise ValueError("Fewer than 20 usable rows after cleaning.")
    return out.reset_index(drop=True)


def analyze(df, cap, boost_minutes):
    d = df.copy()
    d["Hour"] = d["Check_In_Time"].dt.hour
    d["Day"] = d["Check_In_Time"].dt.day_name()
    d["Date"] = d["Check_In_Time"].dt.date
    overall = d["Wait_Minutes"].mean()

    wait = (d.pivot_table(index="Day", columns="Hour", values="Wait_Minutes", aggfunc="mean")
              .reindex(index=DAYS, columns=HOURS))

    dates = sorted(d["Date"].unique())
    grid = pd.MultiIndex.from_product([dates, HOURS], names=["Date", "Hour"]).to_frame(index=False)
    cnt = d.groupby(["Date", "Hour"]).size().rename("n").reset_index()
    grid = grid.merge(cnt, how="left", on=["Date", "Hour"]).fillna({"n": 0})
    grid["Day"] = pd.to_datetime(grid["Date"]).dt.day_name()
    p75 = (grid.groupby(["Day", "Hour"])["n"].quantile(0.75).unstack()
               .reindex(index=DAYS, columns=HOURS).fillna(0))

    boost = (wait > overall + boost_minutes).astype(int)
    needed = np.ceil(p75 / cap).clip(lower=1) + boost
    needed = needed.astype(int)
    return d, overall, wait, needed


def insights(d, overall, wait, needed, avail):
    lines = []
    by_day_n = d.groupby("Day").size().reindex(DAYS)
    by_day_w = d.groupby("Day")["Wait_Minutes"].mean().reindex(DAYS)
    by_hour_w = d.groupby("Hour")["Wait_Minutes"].mean()
    lines.append(f"The data covers {len(d):,} patients from {d['Check_In_Time'].min():%d %b %Y} "
                 f"to {d['Check_In_Time'].max():%d %b %Y}, with an average wait of {overall:.1f} minutes.")
    lines.append(f"The busiest day is {by_day_n.idxmax()} ({int(by_day_n.max()):,} patients); "
                 f"the longest average wait is on {by_day_w.idxmax()} ({by_day_w.max():.1f} min).")
    wh = by_hour_w.idxmax(); bh = by_hour_w.idxmin()
    lines.append(f"Waits peak at {wh:02d}:00 ({by_hour_w.max():.1f} min) and are shortest at "
                 f"{bh:02d}:00 ({by_hour_w.min():.1f} min).")
    night = d[d["Hour"] < 6]["Wait_Minutes"].mean()
    day = d[(d["Hour"] >= 6) & (d["Hour"] < 22)]["Wait_Minutes"].mean()
    if not (np.isnan(night) or np.isnan(day)):
        diff = night - day
        word = "longer" if diff > 0 else "shorter"
        lines.append(f"Night arrivals (00:00-06:00) wait {abs(diff):.1f} minutes {word} than daytime arrivals.")
    gap = avail - needed
    short = int((gap < 0).sum().sum())
    lines.append(f"With the doctors entered below, {short} of 168 hour-and-day slots have fewer doctors than recommended.")
    return lines


# ---------------------------------------------------------------- page
st.title("🔐 Admin Dashboard")
st.caption("Choose a dataset, enter the doctors on duty, and get a staffing recommendation.")

with st.container(border=True):
    source = st.radio("Dataset", ["Project dataset (Kaggle, 9,216 records)", "Upload a new dataset (CSV)"],
                      horizontal=True)
    df = None
    uploaded = not source.startswith("Project")
    if not uploaded:
        try:
            df = load_project_data()
        except Exception as e:
            st.error("Could not load the project database: " + str(e))
    else:
        up = st.file_uploader("Upload a CSV with a check-in date and a wait time column", type=["csv"])
        st.caption("Accepted column names: Patient Admission Date / Check_In_Time and "
                   "Patient Waittime / Wait_Minutes.")
        if up is not None:
            try:
                df = standardize(pd.read_csv(up))
                st.success(f"Loaded {len(df):,} usable records.")
            except Exception as e:
                st.error("Could not read this file: " + str(e))

if df is None or df.empty:
    st.info("Choose a dataset to continue.")
    st.stop()

with st.expander("⚙️ Recommendation settings"):
    c1, c2 = st.columns(2)
    cap = c1.slider("Patients one doctor can see per hour", 1, 6, 1)
    boost_minutes = c2.slider("Add 1 doctor when a slot's average wait is above the overall average by (minutes)",
                              0, 10, 2)

d, overall, wait, needed = analyze(df, cap, boost_minutes)

k1, k2, k3 = st.columns(3)
for col, v, l in ((k1, f"{len(d):,}", "Patient records"),
                  (k2, f"{overall:.1f} min", "Average wait"),
                  (k3, f"{d['Check_In_Time'].min():%b %Y} - {d['Check_In_Time'].max():%b %Y}", "Period covered")):
    size = "1.25rem" if l == "Period covered" else "1.7rem"
    html = ('<div class="stat"><div class="v" style="font-size:' + size + '; line-height:2.6rem">' + v +
            '</div><div class="l">' + l + '</div></div>')
    col.markdown(html, unsafe_allow_html=True)

st.write("")
tab_over, tab_doc, tab_gap = st.tabs(["📊 Overview", "🧑‍⚕️ Doctors", "⚠️ Gaps"])

# ---- doctors tab (built first because the other tabs use the roster)
with tab_doc:
    st.subheader("Doctors on duty")
    st.caption("Enter how many doctors are on duty in each hour. Double-click a cell to edit.")
    n_doc = registered_doctors()
    if n_doc > 0:
        day_n, night_n = n_doc, max(1, round(n_doc / 3))
        st.info(f"Registered doctors: {n_doc}. The table starts with {day_n} doctors by day "
                f"and {night_n} at night. Add or remove doctors on the Emergency Alerts page.")
    else:
        day_n, night_n = 2, 1
    default_avail = pd.DataFrame(
        [[night_n if (h < 7 or h == 23) else day_n for h in HOURS] for _ in DAYS],
        index=DAYS, columns=[str(h) for h in HOURS])
    avail_df = st.data_editor(default_avail, key="roster")
    avail = avail_df.copy()
    avail.columns = HOURS
    avail = avail.apply(pd.to_numeric, errors="coerce").fillna(0)

    st.subheader("Recommended doctors")
    st.caption("Doctors needed = busy-hour patient volume divided by what one doctor can see, "
               "plus 1 doctor when that slot's average wait is above the overall average.")
    rec = needed.copy(); rec.columns = [str(h) for h in HOURS]
    st.dataframe(rec)
    st.download_button("Download recommended roster (CSV)", rec.to_csv().encode("utf-8"),
                       file_name="recommended_roster.csv", mime="text/csv")

gap = avail - needed

# ---- overview tab
with tab_over:
    if uploaded:
        st.subheader("Average wait by day and hour (minutes)")
        fig = px.imshow(wait.round(1), aspect="auto", color_continuous_scale="RdYlGn_r",
                        labels=dict(x="Hour of day", y="Day", color="Avg wait"))
        st.plotly_chart(fig)
    else:
        st.info("The project data heatmap is on the Busy-Hours Heatmap page. "
                "Upload a CSV above to see a heatmap of your own data here.")
    st.subheader("Key findings")
    with st.container(border=True):
        for line in insights(d, overall, wait, needed, avail):
            st.write("- " + line)

# ---- gaps tab
with tab_gap:
    st.subheader("Doctors available minus recommended")
    fig2 = px.imshow(gap, aspect="auto", color_continuous_scale="RdYlGn", zmin=-3, zmax=3,
                     labels=dict(x="Hour of day", y="Day", color="Gap"))
    st.plotly_chart(fig2)
    st.caption("Red means fewer doctors than recommended; green means enough or extra.")

    short = (gap < 0).stack()
    short = short[short].index.tolist()
    if short:
        st.metric("Shortage slots", f"{len(short)} of 168")
        rows = [{"Day": dd, "Hour": f"{hh:02d}:00", "Available": int(avail.loc[dd, hh]),
                 "Recommended": int(needed.loc[dd, hh]),
                 "Action": f"Add {int(needed.loc[dd, hh] - avail.loc[dd, hh])} doctor(s)"} for dd, hh in short]
        st.subheader("Where to add doctors")
        st.dataframe(pd.DataFrame(rows).head(25), hide_index=True)
        if len(rows) > 25:
            st.caption(f"Showing 25 of {len(rows)} shortage slots.")
    else:
        st.success("No shortage slots with the doctors entered.")
