import os
from typing import List, Tuple, Optional, Any
from rapidfuzz import fuzz
import httpx

# Demo catalog (works offline / without keys)
DEMO_JOBS = [
    # Atlanta
    dict(title="UX Designer (Intern)", company="Peachtree Labs", location="Atlanta, GA",
         employment_type="Internship",
         description="Assist with wireframes, low/high-fidelity prototypes in Figma; user testing.",
         apply_url="https://example.com/apply/atl-ux-intern"),
    dict(title="Project Coordinator", company="ATL Tech", location="Atlanta, GA",
         employment_type="Full-time",
         description="Coordinate cross-functional teams, track timelines, document requirements.",
         apply_url="https://example.com/apply/atl-pm-coord"),
    dict(title="Data Analyst I", company="Metro Analytics", location="Atlanta, GA",
         employment_type="Full-time",
         description="SQL-based reporting and dashboarding; entry-level accepted.",
         apply_url="https://example.com/apply/atl-data-analyst"),

    # Dallas
    dict(title="UI/UX Designer", company="Lone Star Apps", location="Dallas, TX",
         employment_type="Full-time",
         description="Own component library and design system; collaborate with React team.",
         apply_url="https://example.com/apply/dal-uiux"),
    dict(title="Project Management Intern", company="DFW Logistics", location="Dallas, TX",
         employment_type="Internship",
         description="Support PMO; maintain Jira boards; update risk registers.",
         apply_url="https://example.com/apply/dal-pm-intern"),

    # Detroit
    dict(title="Product Designer (Junior)", company="Motor City Digital", location="Detroit, MI",
         employment_type="Full-time",
         description="User flows, prototypes, usability studies in mobility/auto domain.",
         apply_url="https://example.com/apply/det-product-designer"),
    dict(title="Business Analyst (Entry)", company="Great Lakes Systems", location="Detroit, MI",
         employment_type="Full-time",
         description="Gather requirements, create specs, assist QA; SQL nice to have.",
         apply_url="https://example.com/apply/det-ba-entry"),

    # Florida / Miami
    dict(title="Marketing & Design Intern", company="Sunrise Health", location="Miami, FL",
         employment_type="Internship",
         description="Content design, social posts, basic analytics; Adobe/Figma helpful.",
         apply_url="https://example.com/apply/mia-mkt-intern"),
    dict(title="Front-End Developer (React)", company="Coastal Web", location="Miami, FL",
         employment_type="Full-time",
         description="React, TypeScript, UX collaboration for accessible web apps.",
         apply_url="https://example.com/apply/mia-frontend"),
]

def _score(job: dict, query: str) -> float:
    blob = " ".join([job["title"], job["company"], job["location"], job["description"]]).lower()
    return float(fuzz.token_set_ratio(query.lower(), blob))


def _filter_and_score_demo(query: str, location: Optional[str], employment_type: Optional[str], limit: int) -> List[dict]:
    items = []
    for j in DEMO_JOBS:
        if location and location.lower() not in j["location"].lower():
            continue
        if employment_type and employment_type.lower() != "any":
            if j["employment_type"].lower() != employment_type.lower():
                continue
        s = _score(j, query)
        j2 = dict(j)
        j2["score"] = round(s, 1)
        items.append(j2)

    
    if not items:
        for j in DEMO_JOBS:
            if employment_type and employment_type.lower() != "any":
                if j["employment_type"].lower() != employment_type.lower():
                    continue
            s = _score(j, query)
            j2 = dict(j); j2["score"] = round(s, 1)
            items.append(j2)

    items.sort(key=lambda x: x["score"], reverse=True)
    return items[:limit]


async def _live_jsearch(query: str, location: Optional[str], employment_type: Optional[str], limit: int) -> Tuple[List[dict], Any]:
    """
    Optional live search via RapidAPI (JSearch).
    Requires env vars:
      RAPIDAPI_KEY=...
      JSEARCH_HOST=jsearch.p.rapidapi.com
    """
    key = os.getenv("RAPIDAPI_KEY")
    host = os.getenv("JSEARCH_HOST", "jsearch.p.rapidapi.com")
    if not key:
        return [], {"reason": "missing RAPIDAPI_KEY"}

    url = f"https://{host}/search"
    params = {
        "query": query,
        "page": "1",
        "num_pages": "1",
        "date_posted": "all",
        "country": "us",
    }
    if location:
        params["query"] = f"{query} jobs in {location}"
    if employment_type and employment_type.lower() != "any":
        params["employment_types"] = employment_type.lower()

    headers = {"x-rapidapi-host": host, "x-rapidapi-key": key}

    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, params=params, headers=headers)
        if r.status_code != 200:
            return [], {"status": r.status_code, "body": r.text}

        data = r.json()
        
        raw = data.get("data") or data.get("jobs") or []
        out = []
        for it in raw:
            title = it.get("title") or it.get("job_title") or "Job"
            company = it.get("company_name") or it.get("employer_name") or "Company"
            loc = it.get("location") or it.get("job_city") or it.get("job_country") or ""
            emp = it.get("job_employment_type") or it.get("employment_type") or "Full-time"
            desc = it.get("description") or it.get("job_description") or ""
            urlx = it.get("job_apply_link") or it.get("apply_link") or it.get("job_google_link") or "https://example.com"
            out.append(dict(
                title=title,
                company=company,
                location=loc,
                employment_type=emp,
                description=desc[:600],
                apply_url=urlx,
                score=_score({"title": title, "company": company, "location": loc, "description": desc}, query)
            ))
        out.sort(key=lambda x: x["score"], reverse=True)
        return out[:limit], {"status": 200, "count": len(out)}


async def search_jobs(
    query: str,
    location: Optional[str] = None,
    employment_type: Optional[str] = None,
    limit: int = 10
) -> Tuple[List[dict], str, Any]:
    """
    Returns (results, source, debug)
    """
    # Try live first; fall back to demo
    try:
        live_results, debug = await _live_jsearch(query, location, employment_type, limit)
        if live_results:
            return live_results, "live", debug
    except Exception as e:
        debug = {"error": str(e)}

    demo = _filter_and_score_demo(query, location, employment_type, limit)
    return demo, "demo", debug
