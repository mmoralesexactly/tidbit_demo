import json
from datetime import datetime
from typing import Any, Dict

import requests
import streamlit as st

# ---------- Page config ----------
st.set_page_config(
    page_title="Email Tidbit + Handoff Demo",
    page_icon="🧪",
    layout="centered",
)

st.title("📨 Email Tidbit + Handoff Demo")

# ---------- Helpers ----------
def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return url
    if not (url.startswith("http://") or url.startswith("https://")):
        url = "https://" + url
    return url

def kv_table(data: Dict[str, Any], title: str = "Other / Additional Fields"):
    if not data:
        return
    with st.expander(title, expanded=False):
        st.json(data)

# ---------- Secrets & API URL ----------
# Prefer REPORT_API_URL; fall back to API_URL if you want to reuse a single secret
API_URL = st.secrets.get("API_URL")

st.title("🧪 Report Generator – API Tester")
st.caption("Enter details and send a test request to your report API.")

if not API_URL:
    st.warning("No API URL found. Add `REPORT_API_URL` (preferred) or `API_URL` to Streamlit secrets.")

# ---------- Minimal Sidebar ----------
with st.sidebar:
    st.subheader("Quick Tips")
    st.markdown(
        "- Website can be `example.com` or `https://example.com` (we'll normalize).\n"
        "- Use the **Download JSON** button to save results.\n"
        "- Check **History** below to revisit prior requests."
    )

# ---------- Session State ----------
if "report_history" not in st.session_state:
    st.session_state.report_history = []  # list of {timestamp, payload, status_code, data|error}

# ---------- Input Form ----------
with st.form("report_form", clear_on_submit=False):
    full_name = st.text_input("Full Name", placeholder="Ada Lovelace")
    job_title = st.text_input("Job Title", placeholder="Head of Data Science")
    company_name = st.text_input("Company Name", placeholder="Example Inc.")
    website = st.text_input("Website", placeholder="https://example.com/")
    industry = st.text_input("Industry", placeholder="Software")

    submitted = st.form_submit_button("Submit", type="primary")

# ---------- Submit Logic ----------
if submitted:
    payload = {
        "full_name": (full_name or "").strip(),
        "job_title": (job_title or "").strip(),
        "company_name": (company_name or "").strip(),
        "website": normalize_url(website),
        "industry": (industry or "").strip(),
    }

    # Basic validation: require all fields
    missing = [k for k, v in payload.items() if not v]
    if missing:
        st.error("Please fill in all fields before submitting.")
    elif not API_URL:
        st.error("Missing API URL in secrets. Set `REPORT_API_URL` or `API_URL`.")
    else:
        with st.spinner("Calling API..."):
            try:
                resp = requests.post(API_URL, json=payload, timeout=60)
                status = resp.status_code
                resp.raise_for_status()
                data = resp.json()

                st.success("Success!")
                st.caption(f"Status: {status}")

                # Expected keys
                company = data.get("company_name", "—")
                quickwin = data.get("selected_quickwin", "—")
                tidbit = data.get("tidbit", "")
                full_report = data.get("full_report", "")

                st.subheader("Summary")
                st.markdown(f"**Company:** {company}")
                st.markdown(f"**Selected Quick Win:** {quickwin}")
                if tidbit:
                    st.markdown("**Tidbit**")
                    st.write(tidbit)

                # Full report in a collapsible (defaults closed)
                with st.expander("Full Report", expanded=False):
                    if isinstance(full_report, str):
                        st.write(full_report)
                    else:
                        st.json(full_report)

                # Show any extra fields returned by the API
                known = {"company_name", "selected_quickwin", "tidbit", "full_report"}
                extras = {k: v for k, v in data.items() if k not in known}
                kv_table(extras)

                # Raw + Download
                with st.expander("Raw JSON", expanded=False):
                    st.json(data)
                    st.download_button(
                        label="Download JSON",
                        data=json.dumps(data, indent=2).encode("utf-8"),
                        file_name=f"report_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.json",
                        mime="application/json",
                    )

                # History
                st.session_state.report_history.insert(
                    0,
                    {
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "payload": payload,
                        "status": status,
                        "data": data,
                    },
                )

            except requests.exceptions.HTTPError:
                err_text = None
                try:
                    err_text = resp.text
                except Exception:
                    pass
                st.error(f"Request failed with status {resp.status_code}.")
                if err_text:
                    with st.expander("Error response body"):
                        st.code(err_text)
                st.session_state.report_history.insert(
                    0,
                    {
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "payload": payload,
                        "status": resp.status_code,
                        "error": err_text or "HTTP error",
                    },
                )
            except requests.exceptions.RequestException as e:
                st.error(f"Request error: {e}")
                st.session_state.report_history.insert(
                    0,
                    {
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "payload": payload,
                        "status": None,
                        "error": str(e),
                    },
                )

# ---------- History Viewer ----------
if st.session_state.report_history:
    with st.expander("History", expanded=False):
        for i, item in enumerate(st.session_state.report_history[:10]):
            st.markdown(f"**{i+1}. {item['timestamp']}** – Status: {item.get('status', '—')}")
            st.code(json.dumps(item.get("payload"), indent=2), language="json")
            if item.get("data"):
                st.json(item["data"])
            elif item.get("error"):
                st.code(str(item["error"]))
            st.divider()
