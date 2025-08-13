import io
import json
import httpx
import streamlit as st


st.set_page_config(page_title="Path in Motion - Job Search", page_icon="👜", layout="wide")



BASE_URL = "http://127.0.0.1:8000"

def badge(text):
    st.markdown(f"<span style='padding:4px 8px;border-radius:999px;background:#223015;color:#EDE6D6;font-size:12px'>{text}</span>", unsafe_allow_html=True)

def job_card(job):
    with st.container(border=True):
        st.subheader(job["title"])
        cols = st.columns([2,1,1,1,1])
        cols[0].write(job["company"])
        cols[1].write(job["location"])
        cols[2].write(job["employment_type"])
        cols[3].write(f"Score {job.get('score', 0):.0f}")
        st.write(job["description"])
        st.link_button("View / Apply", job["apply_url"])



st.markdown("## 👜 Path in Motion - Job Search")
tab_search, tab_match = st.tabs(["🔎 Search", "📄 Résumé Match"])

# Search tab 
with tab_search:
    q = st.text_input("Search Jobs", value="Project Management", placeholder="e.g., UX design, data analyst")
    loc = st.text_input("Location", value="Atlanta, GA")
    emp = st.selectbox("Employment Type", ["Any", "Internship", "Part-time", "Full-time"], index=0)

    col_btn, _ = st.columns([1,5])
    if col_btn.button("Search", use_container_width=True):
        try:
            payload = {"query": q, "location": loc or None, "employment_type": emp if emp != "Any" else None, "limit": 10}
            with httpx.Client(timeout=20) as client:
                r = client.post(f"{BASE_URL}/api/search", json=payload)
            if r.status_code == 200:
                data = r.json()
                st.success(f"Found {data['count']} results (source: {data.get('source')})")
                for job in data["results"]:
                    job_card(job)
            else:
                st.error(f"HTTP {r.status_code}")
                try:
                    st.write(r.json())
                except Exception:
                    st.write(r.text)
        except Exception as e:
            st.error(str(e))

# --- Resume Match tab ---
with tab_match:
    st.write("Upload your résumé (PDF). We’ll find the best matches.")
    up = st.file_uploader("Choose PDF", type=["pdf"])
    loc2 = st.text_input("Preferred Location (optional)", value="Atlanta, GA")
    emp2 = st.selectbox("Employment Type (optional)", ["Any", "Internship", "Part-time", "Full-time"], index=1)

    if st.button("Find Matches", type="primary"):
        if not up:
            st.warning("Please upload a PDF résumé.")
        else:
            try:
                files = {"file": (up.name, io.BytesIO(up.getvalue()), "application/pdf")}
                data = {
                    "location": loc2,
                    "employment_type": None if emp2 == "Any" else emp2
                }
                with httpx.Client(timeout=30) as client:
                    r = client.post(f"{BASE_URL}/api/match_resume", files=files, data=data)
                if r.status_code == 200:
                    data = r.json()
                    st.success(f"Top {data['count']} matches (source: {data.get('source')})")
                    st.caption(f"Query built from résumé: {data.get('debug', {}).get('query','')}")
                    for job in data["results"]:
                        job_card(job)
                else:
                    st.error(f"HTTP {r.status_code}")
                    try:
                        st.write(r.json())
                    except Exception:
                        st.write(r.text)
            except Exception as e:
                st.error(str(e))
