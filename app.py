import streamlit as st
import pandas as pd
from datetime import date, datetime, time, timedelta
from supabase import create_client, Client
from groq import Groq
import io

st.set_page_config(page_title="PIA TSR Tracker", page_icon="✈️", layout="wide")

def get_secret(name, default=None):
    try:
        return st.secrets[name]
    except Exception:
        return default

@st.cache_resource
def get_db():
    url = get_secret("SUPABASE_URL")
    key = get_secret("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)

@st.cache_resource
def get_auth_client():
    url = get_secret("SUPABASE_URL")
    key = get_secret("SUPABASE_ANON_KEY")
    if not url or not key:
        return None
    return create_client(url, key)

def compliance_dates(issue_date, category, days=None):
    start = issue_date + timedelta(days=1)
    if category == "Immediate (Prior Next Flight)":
        return start, None, None
    if category == "Urgent (72 Hrs)":
        cutoff_dt = datetime.combine(start, time.min) + timedelta(hours=72)
        return start, cutoff_dt.date(), cutoff_dt
    if category == "Normal (07 Days)":
        n = 7
    else:
        n = int(days or 1)
    return start, start + timedelta(days=n-1), None

def records():
    db = get_db()
    if db is None:
        return []
    return db.table("tsr_records").select("*").order("created_at", desc=True).execute().data or []

def require_role(*roles):
    if st.session_state.get("role") not in roles:
        st.error("You do not have permission to use this function.")
        st.stop()

def login():
    st.title("✈️ PIA Technical Services Engineering")
    st.subheader("TSR Record Tracker")
    st.info("Sign in using the account created by your application administrator.")
    with st.form("login"):
        email = st.text_input("Office email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", use_container_width=True)
    if submitted:
        auth = get_auth_client()
        db = get_db()
        if auth is None or db is None:
            st.error("Application is not configured. Check Supabase settings.")
            return
        try:
            auth.auth.sign_in_with_password({"email": email.strip(), "password": password})
            profile = db.table("profiles").select("full_name,role,active").eq("email", email.strip().lower()).single().execute().data
            if not profile or not profile.get("active", False):
                st.error("Your account is not activated. Contact the application administrator.")
                return
            st.session_state["logged_in"] = True
            st.session_state["email"] = email.strip().lower()
            st.session_state["full_name"] = profile.get("full_name") or email
            st.session_state["role"] = profile.get("role", "viewer")
            st.rerun()
        except Exception:
            st.error("Login failed. Check your email/password or contact the administrator.")

def add_audit(action, tsr_number=None, details=None):
    db = get_db()
    db.table("audit_logs").insert({
        "username": st.session_state.get("email"),
        "action": action,
        "tsr_number": tsr_number,
        "details": details or {}
    }).execute()

def make_tsr(data):
    db = get_db()
    result = db.rpc("create_tsr", {"p_data": data}).execute()
    return result.data

def show_dashboard():
    st.title("TSR Dashboard")
    rows = records()
    current_year = date.today().year
    this_year = [r for r in rows if r.get("year") == current_year]
    active = [r for r in this_year if r.get("status") not in ("Closed", "Cancelled")]
    today = date.today()
    overdue = [r for r in active if r.get("cutoff_date") and date.fromisoformat(r["cutoff_date"]) < today]
    pending = [r for r in active if r.get("status") not in ("Closed", "Cancelled")]
    last = rows[0] if rows else None
    cols = st.columns(4)
    cols[0].metric("Last issued TSR", last["tsr_number"] if last else "—")
    cols[1].metric(f"TSRs issued in {current_year}", len(this_year))
    cols[2].metric("Pending / active", len(pending))
    cols[3].metric("Overdue", len(overdue))
    st.divider()
    st.subheader("Recently issued TSRs")
    if rows:
        df = pd.DataFrame(rows)
        display = ["tsr_number","issue_date","aircraft_registration","ata_chapter","compliance_category","cutoff_date","issuing_engineer","status"]
        display = [c for c in display if c in df.columns]
        st.dataframe(df[display].head(15), use_container_width=True, hide_index=True)
    else:
        st.info("No TSR records have been entered yet.")

def generate_page():
    require_role("admin", "issuer")
    st.title("Generate New TSR")
    st.caption("The TSR number is allocated by the database when you submit the form.")
    with st.form("new_tsr", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        issue_date = c1.date_input("Date of issue", value=date.today())
        aircraft_type = c2.text_input("Aircraft type", placeholder="B777-300ER")
        aircraft_registration = c3.text_input("Aircraft registration", placeholder="AP-BHV")
        c4, c5, c6 = st.columns(3)
        flight_number = c4.text_input("Flight number", placeholder="PK-317")
        station = c5.text_input("Station", placeholder="LHE-KHI")
        ata_chapter = c6.text_input("ATA chapter", placeholder="36-11")
        c7, c8, c9 = st.columns(3)
        repeat_status = c7.text_input("Repeat status", value="R0")
        criticality = c8.selectbox("Defect criticality", ["Critical", "Major", "Minor", "Not specified"])
        compliance = c9.selectbox("Compliance time", [
            "Immediate (Prior Next Flight)", "Urgent (72 Hrs)",
            "Normal (07 Days)", "Other"
        ])
        other_days = None
        if compliance == "Other":
            other_days = st.number_input("Other compliance time (calendar days)", min_value=1, max_value=365, value=10)
        defect_subject = st.text_input("Defect subject / short title")
        defect_description = st.text_area("Defect description", height=120)
        recommended_action = st.text_area("Recommended action", height=160)
        c10, c11 = st.columns(2)
        fim_reference = c10.text_input("FIM reference")
        amm_reference = c11.text_input("AMM reference")
        mat_history = st.text_area("MAT history / references")
        issuing_engineer = st.text_input("Issuing engineer name", value=st.session_state.get("full_name",""))
        c12, c13 = st.columns(2)
        department = c12.text_input("Department / section", value="Technical Services Engineering")
        remarks = c13.text_input("Remarks")
        submitted = st.form_submit_button("Generate & Save TSR", type="primary", use_container_width=True)
    if submitted:
        if not aircraft_registration.strip() or not defect_subject.strip() or not issuing_engineer.strip():
            st.error("Please enter at least aircraft registration, defect subject and issuing engineer.")
            return
        category = compliance if compliance != "Other" else "Other"
        start, cutoff, cutoff_dt = compliance_dates(issue_date, category, other_days)
        data = {
            "issue_date": issue_date.isoformat(),
            "aircraft_type": aircraft_type.strip(),
            "aircraft_registration": aircraft_registration.strip().upper(),
            "flight_number": flight_number.strip(),
            "station": station.strip(),
            "ata_chapter": ata_chapter.strip(),
            "repeat_status": repeat_status.strip(),
            "defect_criticality": criticality,
            "compliance_category": category,
            "compliance_days": int(other_days) if category == "Other" else (7 if category == "Normal (07 Days)" else (3 if category == "Urgent (72 Hrs)" else None)),
            "compliance_start_date": start.isoformat(),
            "cutoff_date": cutoff.isoformat() if cutoff else None,
            "cutoff_datetime": cutoff_dt.isoformat() if cutoff_dt else None,
            "defect_subject": defect_subject.strip(),
            "defect_description": defect_description,
            "recommended_action": recommended_action,
            "fim_reference": fim_reference,
            "amm_reference": amm_reference,
            "mat_history": mat_history,
            "issuing_engineer": issuing_engineer.strip(),
            "department": department,
            "remarks": remarks,
            "status": "Issued",
            "created_by": st.session_state.get("email")
        }
        try:
            result = make_tsr(data)
            if isinstance(result, list):
                result = result[0]
            tsr_no = result.get("tsr_number") if isinstance(result, dict) else str(result)
            add_audit("TSR generated", tsr_no, {"aircraft": aircraft_registration, "subject": defect_subject})
            st.success(f"Successfully generated {tsr_no}")
            st.info(f"Compliance starts: {start.strftime('%d-%b-%Y')} | Cut-off: {cutoff.strftime('%d-%b-%Y') if cutoff else 'Prior to Next Flight'}")
        except Exception as e:
            st.error(f"Could not save TSR. Check database setup. Details: {e}")

def register_page():
    st.title("TSR Register")
    rows = records()
    if not rows:
        st.info("No TSR records found.")
        return
    df = pd.DataFrame(rows)
    search = st.text_input("Search TSR number, aircraft, ATA, subject or engineer")
    year_values = sorted(df["year"].dropna().unique().tolist(), reverse=True) if "year" in df else []
    selected_year = st.selectbox("Year", ["All"] + [str(y) for y in year_values])
    status_values = ["All"] + sorted(df["status"].dropna().unique().tolist())
    selected_status = st.selectbox("Status", status_values)
    if selected_year != "All":
        df = df[df["year"] == int(selected_year)]
    if selected_status != "All":
        df = df[df["status"] == selected_status]
    if search:
        cols = [c for c in ["tsr_number","aircraft_registration","ata_chapter","defect_subject","issuing_engineer"] if c in df]
        mask = False
        for col in cols:
            mask = mask | df[col].fillna("").astype(str).str.contains(search, case=False, regex=False)
        df = df[mask]
    display_cols = ["tsr_number","issue_date","aircraft_type","aircraft_registration","flight_number","ata_chapter","defect_subject","compliance_category","cutoff_date","issuing_engineer","status"]
    display_cols = [c for c in display_cols if c in df.columns]
    st.dataframe(df[display_cols], use_container_width=True, hide_index=True)
    st.download_button("Download filtered register (CSV)", df.to_csv(index=False).encode("utf-8-sig"), "tsr_register.csv", "text/csv")
    selected = st.selectbox("Open TSR details", ["Select"] + df["tsr_number"].tolist())
    if selected != "Select":
        item = next(x for x in rows if x["tsr_number"] == selected)
        st.subheader(selected)
        st.json(item)
        if st.session_state.get("role") in ("admin","issuer"):
            new_status = st.selectbox("Update status", ["Issued","Pending Compliance","Under Action","Rectified / Awaiting Closure","Closed","Cancelled"], index=["Issued","Pending Compliance","Under Action","Rectified / Awaiting Closure","Closed","Cancelled"].index(item.get("status","Issued")) if item.get("status") in ["Issued","Pending Compliance","Under Action","Rectified / Awaiting Closure","Closed","Cancelled"] else 0)
            reason = st.text_input("Reason (mandatory for cancellation)")
            if st.button("Save status"):
                if new_status == "Cancelled" and not reason.strip():
                    st.error("Enter a cancellation reason.")
                else:
                    get_db().table("tsr_records").update({"status":new_status, "remarks": (item.get("remarks") or "") + (f" | Status note: {reason}" if reason else "")}).eq("tsr_number",selected).execute()
                    add_audit("Status changed", selected, {"new_status":new_status,"reason":reason})
                    st.success("Status updated. Refresh the page.")
                    st.rerun()

def compliance_page():
    st.title("Compliance Monitoring")
    rows = records()
    today = date.today()
    data = []
    for r in rows:
        if r.get("status") in ("Closed","Cancelled"):
            continue
        cutoff = r.get("cutoff_date")
        if r.get("compliance_category") == "Immediate (Prior Next Flight)":
            state, remaining = "Prior to Next Flight", "Immediate"
        elif cutoff:
            d = date.fromisoformat(cutoff)
            remaining_days = (d - today).days
            state = "Overdue" if remaining_days < 0 else ("Due Soon" if remaining_days <= 2 else "Within Timeline")
            remaining = f"{remaining_days} day(s)" if remaining_days >= 0 else f"{abs(remaining_days)} day(s) overdue"
        else:
            state, remaining = "Not calculated", "—"
        data.append({"TSR":r.get("tsr_number"),"Aircraft":r.get("aircraft_registration"),"Issue Date":r.get("issue_date"),"Compliance":r.get("compliance_category"),"Cut-off":cutoff or "Prior to Next Flight","Remaining":remaining,"Condition":state,"Engineer":r.get("issuing_engineer")})
    if data:
        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.success("No active TSRs requiring compliance monitoring.")

def reports_page():
    st.title("Reports & Analytics")
    rows = records()
    if not rows:
        st.info("No data available.")
        return
    df = pd.DataFrame(rows)
    if "year" in df:
        st.subheader("TSR issuance by year")
        st.bar_chart(df.groupby("year").size())
    if "aircraft_registration" in df:
        st.subheader("TSRs by aircraft")
        st.bar_chart(df.groupby("aircraft_registration").size().sort_values(ascending=False).head(15))
    if "status" in df:
        st.subheader("TSR status distribution")
        st.bar_chart(df.groupby("status").size())
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="TSR Register")
    st.download_button("Download Excel report", out.getvalue(), "tsr_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

def ai_page():
    st.title("Groq AI Assistant")
    st.caption("Ask questions about the TSR register. AI answers are based on records retrieved from the database.")
    api_key = get_secret("GROQ_API_KEY")
    if not api_key:
        st.warning("Groq API key is not configured. The rest of the tracker will continue to work.")
        return
    question = st.text_area("Your question", placeholder="How many TSRs are overdue for AP-BHV?")
    if st.button("Ask AI", type="primary"):
        rows = records()
        safe_rows = [{k:r.get(k) for k in ["tsr_number","issue_date","aircraft_registration","aircraft_type","ata_chapter","defect_subject","compliance_category","cutoff_date","issuing_engineer","status"]} for r in rows]
        try:
            client = Groq(api_key=api_key)
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role":"system","content":"You are an office TSR register assistant. Answer only from the supplied TSR records. If information is absent, say so. Never invent a TSR number or compliance date. Do not allocate numbers."},
                    {"role":"user","content":f"TSR records (JSON): {safe_rows}\n\nQuestion: {question}"}
                ],
                temperature=0.1
            )
            st.markdown(response.choices[0].message.content)
        except Exception as e:
            st.error(f"AI request failed: {e}")

def main():
    if not get_secret("SUPABASE_URL") or not get_secret("SUPABASE_SERVICE_ROLE_KEY") or not get_secret("SUPABASE_ANON_KEY"):
        st.error("Missing Supabase configuration. Follow README.md and add the required Streamlit secrets.")
        st.stop()
    if not st.session_state.get("logged_in"):
        login()
        return
    with st.sidebar:
        st.title("✈️ TSR Tracker")
        st.write(st.session_state.get("full_name"))
        st.caption(f"Role: {st.session_state.get('role')}")
        page = st.radio("Navigation", ["Dashboard","Generate New TSR","TSR Register","Compliance Monitoring","Reports & Analytics","Groq AI Assistant"])
        if st.button("Log out"):
            for k in ["logged_in","email","full_name","role"]:
                st.session_state.pop(k, None)
            st.rerun()
    if page == "Dashboard": show_dashboard()
    elif page == "Generate New TSR": generate_page()
    elif page == "TSR Register": register_page()
    elif page == "Compliance Monitoring": compliance_page()
    elif page == "Reports & Analytics": reports_page()
    else: ai_page()

main()
