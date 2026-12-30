import os
import sqlite3
import tempfile
import re
import time
from datetime import datetime
from urllib.parse import quote

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Emergency Alerts", layout="wide")

DEFAULT_DOCTORS = [("Dr. Anita Rao", ""), ("Dr. Ravi Kumar", ""), ("Dr. Meena Shetty", "")]
DB = os.path.join(tempfile.gettempdir(), "er_alerts_v2.db")
REPLIES = {"Available now": 0, "Available in 5 min": 5,
           "Available in 15 min": 15, "Cannot come": 999}
PRIORITY = ["Critical", "Serious", "Stable"]
ESCALATE_AFTER = 120  # seconds without a reply


def db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "created TEXT, ts REAL, level TEXT, message TEXT, open INTEGER)")
    con.execute("CREATE TABLE IF NOT EXISTS replies(alert_id INTEGER, doctor TEXT,"
                "reply TEXT, eta INTEGER, at TEXT, ts REAL, PRIMARY KEY(alert_id, doctor))")
    con.execute("CREATE TABLE IF NOT EXISTS assigns(alert_id INTEGER, doctor TEXT,"
                "patient TEXT, priority TEXT, at TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS doctors(name TEXT PRIMARY KEY, phone TEXT)")
    if con.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0:
        con.executemany("INSERT INTO doctors VALUES(?,?)", DEFAULT_DOCTORS)
        con.commit()
    return con


def get_doctors():
    con = db()
    rows = con.execute("SELECT name, phone FROM doctors ORDER BY rowid").fetchall()
    con.close()
    return rows


def now_unused():
    return None


def now():
    return datetime.now().strftime("%H:%M:%S")


def active_alert(con):
    return con.execute("SELECT id, created, level, message, ts FROM alerts "
                       "WHERE open=1 ORDER BY id DESC LIMIT 1").fetchone()


def run_every(sec):
    def deco(fn):
        frag = getattr(st, "fragment", None)
        return frag(run_every=sec)(fn) if frag else fn
    return deco


DOC_ROWS = get_doctors()
DOCTORS = [r[0] for r in DOC_ROWS]
PHONES = dict(DOC_ROWS)

st.title("Emergency Alerts")
st.caption("Demo: alerts appear on the doctors' phones through this app link. "
           "No real SMS is sent. Alerts reset if the app restarts.")

tab_doc, tab_admin = st.tabs(["Doctor view (phone)", "Admin control"])

# ------------------------------------------------------------ doctor view
with tab_doc:
    @run_every(3)
    def doctor_panel():
        doc = st.selectbox("I am", DOCTORS, key="me")
        con = db()
        a = active_alert(con)
        if not a:
            st.success("No active emergency.")
            con.close()
            return
        aid, created, _, level, msg = a[0], a[1], a[4], a[2], a[3]
        st.error(f"EMERGENCY ({level}) at {created}\n\n{msg}")
        mine = con.execute("SELECT reply, at FROM replies WHERE alert_id=? AND doctor=?",
                           (aid, doc)).fetchone()
        if mine:
            st.info(f"You replied: {mine[0]} (at {mine[1]})")
        for label, eta in REPLIES.items():
            if st.button(label, key=f"r_{label}"):
                con.execute("INSERT OR REPLACE INTO replies VALUES(?,?,?,?,?,?)",
                            (aid, doc, label, eta, now(), time.time()))
                con.commit()
                st.rerun()
        got = con.execute("SELECT patient, priority FROM assigns WHERE alert_id=? AND doctor=?",
                          (aid, doc)).fetchall()
        for p, pr in got:
            st.warning(f"Patient assigned to you: {p} (Priority: {pr})")
        con.close()
    doctor_panel()

# ------------------------------------------------------------ admin view
with tab_admin:
    if not st.session_state.get("is_admin"):
        st.warning("Please log in on the Admin page first (username admin).")
    else:
        with st.expander("Manage doctors (shared with the Admin page)", expanded=False):
            st.write("Registered doctors: " + str(len(DOCTORS)))
            with st.form("add_doc", clear_on_submit=True):
                nm = st.text_input("Doctor name")
                ph = st.text_input("Mobile number (optional, 10 digits)")
                addd = st.form_submit_button("Add doctor")
            if addd and nm.strip():
                c0 = db()
                c0.execute("INSERT OR REPLACE INTO doctors VALUES(?,?)", (nm.strip(), ph.strip()))
                c0.commit(); c0.close()
                st.rerun()
            if DOCTORS:
                rm = st.selectbox("Remove a doctor", ["(none)"] + DOCTORS)
                if st.button("Remove") and rm != "(none)":
                    c0 = db()
                    c0.execute("DELETE FROM doctors WHERE name=?", (rm,))
                    c0.commit(); c0.close()
                    st.rerun()
        con = db()
        a = active_alert(con)
        if not a:
            with st.form("raise"):
                level = st.selectbox("Level", ["Critical", "High", "Mass casualty"])
                msg = st.text_input("Message", "Multiple accident victims arriving in 10 minutes")
                send = st.form_submit_button("Send alert to all doctors")
            if send:
                con.execute("INSERT INTO alerts(created, ts, level, message, open) VALUES(?,?,?,?,1)",
                            (now(), time.time(), level, msg))
                con.commit()
                st.rerun()
        else:
            aid, created, level_a, msg_a, ts = a[0], a[1], a[2], a[3], a[4]

            @run_every(3)
            def admin_panel():
                c = db()
                elapsed = int(time.time() - ts)
                st.error(f"ACTIVE ({level_a}) sent {created}: {msg_a}")
                rows = c.execute("SELECT doctor, reply, eta, at, ts FROM replies WHERE alert_id=? "
                                 "ORDER BY eta", (aid,)).fetchall()
                replied = {r[0] for r in rows}
                silent = [d for d in DOCTORS if d not in replied]

                k1, k2, k3 = st.columns(3)
                k1.metric("Time since alert", f"{elapsed // 60}m {elapsed % 60}s")
                k2.metric("Doctors replied", f"{len(replied)} / {len(DOCTORS)}")
                ok_now = [r for r in rows if r[2] < 999]
                k3.metric("Can come", len(ok_now))

                if silent and elapsed > ESCALATE_AFTER:
                    st.warning("ESCALATE: no reply after 2 minutes from " + ", ".join(silent) +
                               ". Call them directly.")

                table = [{"Doctor": r[0], "Reply": r[1],
                          "Replied after": f"{int(r[4] - ts)} sec", "Time": r[3]} for r in rows]
                table += [{"Doctor": d, "Reply": "No reply yet", "Replied after": "-", "Time": "-"}
                          for d in silent]
                st.subheader("Doctor replies")
                st.dataframe(pd.DataFrame(table), hide_index=True)

                loads = dict(c.execute("SELECT doctor, COUNT(*) FROM assigns WHERE alert_id=? "
                                       "GROUP BY doctor", (aid,)).fetchall())
                avail = [r[0] for r in rows if r[2] < 999]
                st.subheader("Allocate a patient")
                if not avail:
                    st.info("Waiting for a doctor to reply as available.")
                else:
                    best = sorted(ok_now, key=lambda r: (r[2], loads.get(r[0], 0)))[0]
                    st.success(f"Suggested: {best[0]} ({best[1]}, {loads.get(best[0], 0)} patients "
                               "so far). Fastest reply with the lightest load.")
                    with st.form("assign", clear_on_submit=True):
                        who = st.selectbox("Doctor", avail, index=avail.index(best[0]))
                        pat = st.text_input("Patient (name or ID)")
                        pri = st.selectbox("Priority", PRIORITY)
                        ok = st.form_submit_button("Allocate")
                    if ok and pat.strip():
                        c.execute("INSERT INTO assigns VALUES(?,?,?,?,?)",
                                  (aid, who, pat.strip(), pri, now()))
                        c.commit()
                        st.rerun()
                asg = c.execute("SELECT doctor, patient, priority, at FROM assigns WHERE alert_id=? "
                                "ORDER BY CASE priority WHEN 'Critical' THEN 0 "
                                "WHEN 'Serious' THEN 1 ELSE 2 END", (aid,)).fetchall()
                if asg:
                    st.subheader("Allocations (most urgent first)")
                    st.dataframe(pd.DataFrame(asg, columns=["Doctor", "Patient", "Priority", "Time"]),
                                 hide_index=True)
                c.close()
            admin_panel()

            st.subheader("Send on WhatsApp")
            st.caption("Enter each doctor's mobile number once. Tap a button and WhatsApp opens "
                       "with the alert already typed. Press send in WhatsApp.")
            APP_LINK = "https://er-wait-optimizer.streamlit.app/Emergency_Alerts"
            text = (f"EMERGENCY ({level_a}): {msg_a}. Please reply with your arrival time here: "
                    + APP_LINK)
            for i, dname in enumerate(DOCTORS):
                c1, c2 = st.columns([2, 1])
                num = c1.text_input(f"{dname} mobile number", key=f"wa_{dname}",
                                    value=PHONES.get(dname, ""), placeholder="10-digit number")
                digits = re.sub(r"\D", "", num or "")
                if len(digits) == 10:
                    digits = "91" + digits
                if len(digits) >= 11:
                    c2.markdown(f"<br><a href='https://wa.me/{digits}?text={quote(text)}' "
                                "target='_blank'>Open WhatsApp</a>", unsafe_allow_html=True)
            if st.button("Close alert"):
                con.execute("UPDATE alerts SET open=0 WHERE id=?", (aid,))
                con.commit()
                st.rerun()
        con.close()
