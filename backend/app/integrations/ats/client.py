"""Public job-source adapters. No login-page or CAPTCHA bypassing."""
import asyncio
import html
import ipaddress
import json
import re
import socket
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from app.integrations.ats import ashby, greenhouse, lever
from app.integrations.ats.common import contact_email, safe_job

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{company}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{company}?includeCompensation=true",
}
NORMALIZERS = {"greenhouse": greenhouse.normalize, "lever": lever.normalize, "ashby": ashby.normalize}

PUBLIC_FEEDS = {
    "arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
    "remoteok": "https://remoteok.com/api",
    "remotive": "https://remotive.com/api/remote-jobs",
}


async def fetch_board(board: dict[str, str], profile: dict[str, Any] | None = None) -> list[dict[str, str]]:
    provider, company = board["provider"], board.get("company", "")
    if provider == "jobicy":
        return await fetch_jobicy()
    if provider == "weworkremotely":
        return await fetch_weworkremotely()
    if provider == "himalayas":
        return await fetch_himalayas(profile) if profile else []
    if provider == "getonboard":
        return await fetch_getonboard(profile) if profile else []
    if provider == "workable":
        return await fetch_workable(company)
    if provider == "smartrecruiters":
        return await fetch_smartrecruiters(company)
    if provider == "recruitee":
        return await fetch_recruitee(company)
    if provider == "personio":
        return await fetch_personio(company)
    if provider in {"workday", "teamtailor", "jobvite", "icims", "manual"}:
        return await fetch_public_career_page(company)
    if provider in PUBLIC_FEEDS:
        return await fetch_public_feed(provider)
    if provider not in URLS:
        raise ValueError(f"Unsupported ATS provider: {provider}")
    async with httpx.AsyncClient(timeout=25, follow_redirects=True,
            headers={"User-Agent": "JobScout/0.1 (personal job-search assistant)"}) as client:
        response = await client.get(URLS[provider].format(company=company))
        response.raise_for_status()
        body: Any = response.json()
    items = body if isinstance(body, list) else body.get("jobs", [])
    normalize = NORMALIZERS[provider]
    jobs = [safe_job(normalize(item, company)) for item in items if isinstance(item, dict)]
    return [job for job in jobs if job]


async def fetch_recruitee(company: str) -> list[dict[str, str]]:
    """Read Recruitee's documented public offers endpoint for a company slug."""
    url = f"https://{company}.recruitee.com/api/offers/"
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(url, headers={"Accept": "application/json"})
        response.raise_for_status()
        body: Any = response.json()
    items = body if isinstance(body, list) else body.get("offers", []) if isinstance(body, dict) else []
    jobs = []
    for item in items:
        if not isinstance(item, dict):
            continue
        link = str(item.get("careers_url", "") or item.get("url", ""))
        apply_link = str(item.get("careers_apply_url", "") or item.get("apply_url", "") or link)
        location = item.get("location", "")
        if isinstance(location, dict):
            location = ", ".join(str(location.get(key, "")) for key in ("city", "country") if location.get(key))
        elif isinstance(location, list):
            location = ", ".join(str(x.get("city", "")) if isinstance(x, dict) else str(x) for x in location)
        description = str(item.get("description", "") or item.get("description_plain", ""))
        company_name = item.get("company", {})
        company_name = company_name.get("name", company) if isinstance(company_name, dict) else str(company_name or company)
        job = safe_job({"source_id": str(item.get("id", link)), "title": str(item.get("title", "")),
            "company": str(company_name), "location": str(location), "url": link, "apply_url": apply_link,
            "description": description, "posted_at": str(item.get("created_at", "")),
            "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_personio(company: str) -> list[dict[str, str]]:
    """Read Personio's public XML feed for published career-page positions."""
    url = f"https://{company}.jobs.personio.de/xml?language=en"
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
    root = ET.fromstring(response.content)
    jobs = []
    for item in root.findall(".//position"):
        job_id = (item.findtext("id") or "").strip()
        title = (item.findtext("name") or "").strip()
        link = f"https://{company}.jobs.personio.de/job/{job_id}" if job_id else ""
        location = ", ".join(value for value in (
            (item.findtext("office") or "").strip(),
            (item.findtext("subcompany") or "").strip(),
        ) if value)
        description = "\n".join((item.findtext(name) or "").strip() for name in
            ("jobDescription", "jobDescriptionPlain", "description") if (item.findtext(name) or "").strip())
        job = safe_job({"source_id": job_id or link, "title": title, "company": company,
            "location": location, "url": link, "apply_url": link, "description": description,
            "posted_at": (item.findtext("createdAt") or "").strip(), "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def _validate_public_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or parsed.username or parsed.password:
        raise ValueError("Use a public HTTPS careers or job posting URL.")
    if host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("Local and internal URLs cannot be used as job sources.")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise ValueError("Local and private IP addresses cannot be used as job sources.")
    except ValueError as exc:
        if "cannot be used" in str(exc):
            raise
    else:
        return value.strip()
    try:
        addresses = await asyncio.to_thread(socket.getaddrinfo, host, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(entry[4][0]).is_global for entry in addresses):
            raise ValueError("The job source URL must resolve to a public address.")
    except OSError as exc:
        raise ValueError("Could not resolve the public job source URL.") from exc
    return value.strip()


def _jsonld_postings(value: Any) -> list[dict[str, Any]]:
    postings: list[dict[str, Any]] = []
    if isinstance(value, list):
        for child in value:
            postings.extend(_jsonld_postings(child))
    elif isinstance(value, dict):
        kinds = value.get("@type", [])
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if any(str(kind).rstrip("/").split("/")[-1] == "JobPosting" for kind in kinds):
            postings.append(value)
        for key in ("@graph", "mainEntity", "itemListElement"):
            if key in value:
                postings.extend(_jsonld_postings(value[key]))
    return postings


def _schema_location(value: Any) -> str:
    entries = value if isinstance(value, list) else [value]
    locations = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        address = entry.get("address", entry)
        if isinstance(address, dict):
            text = ", ".join(str(address.get(key, "")) for key in
                ("addressLocality", "addressRegion", "addressCountry") if address.get(key))
            if text:
                locations.append(text)
    return " / ".join(dict.fromkeys(locations))


async def fetch_public_career_page(raw_url: str) -> list[dict[str, str]]:
    """Read public JobPosting JSON-LD from a manually supplied careers page."""
    url = await _validate_public_url(raw_url)
    async with httpx.AsyncClient(timeout=25, follow_redirects=False,
            headers={"User-Agent": "ZAWEZO/0.2 personal job search", "Accept": "text/html,application/xhtml+xml"}) as client:
        response = None
        for _ in range(6):
            response = await client.get(url)
            if response.status_code not in {301, 302, 303, 307, 308}:
                break
            location = response.headers.get("location")
            if not location:
                response.raise_for_status()
            url = await _validate_public_url(urljoin(url, location))
        if response is None:
            return []
        response.raise_for_status()
        if len(response.content) > 5_000_000:
            raise ValueError("The careers page is larger than the 5 MB read limit.")
        markup = response.text
    scripts = re.findall(r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script\s*>", markup, re.I | re.S)
    parsed_docs = []
    for script in scripts:
        try:
            parsed_docs.append(json.loads(html.unescape(script.strip())))
        except (json.JSONDecodeError, TypeError):
            continue
    jobs = []
    for item in (posting for doc in parsed_docs for posting in _jsonld_postings(doc)):
        organization = item.get("hiringOrganization", {})
        organization = organization.get("name", "") if isinstance(organization, dict) else str(organization)
        title = str(item.get("title", ""))
        link = urljoin(url, str(item.get("url", "")) or url)
        identifier = item.get("identifier", "")
        if isinstance(identifier, dict):
            identifier = identifier.get("value", "") or identifier.get("name", "")
        description = str(item.get("description", ""))
        salary = item.get("baseSalary", {})
        salary = str(salary.get("value", {}).get("value", "")) if isinstance(salary, dict) and isinstance(salary.get("value"), dict) else ""
        job = safe_job({"source_id": str(identifier or link), "title": title, "company": str(organization or urlsplit(url).hostname),
            "location": _schema_location(item.get("jobLocation", "")), "url": link, "apply_url": link,
            "salary": salary, "conditions": str(item.get("employmentType", "")), "description": description,
            "posted_at": str(item.get("datePosted", "")), "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_jobicy() -> list[dict[str, str]]:
    """Public Jobicy feed scoped to Latin America and worldwide remote roles."""
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get("https://jobicy.com/api/jobs", params={"count": 100, "geo": "latam,anywhere"})
        response.raise_for_status()
        body: Any = response.json()
    items = body.get("jobs", []) if isinstance(body, dict) else []
    jobs = []
    for item in items:
        if not isinstance(item, dict):
            continue
        link = str(item.get("url", ""))
        description = str(item.get("jobDescription", "") or item.get("jobExcerpt", ""))
        job = safe_job({"source_id": str(item.get("id", link)), "title": str(item.get("jobTitle", "")),
            "company": str(item.get("companyName", "")), "location": str(item.get("jobGeo", "LATAM / Anywhere")),
            "url": link, "apply_url": link, "description": description,
            "posted_at": str(item.get("pubDate", "")), "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_weworkremotely() -> list[dict[str, str]]:
    """Read WWR's public RSS feed and preserve the original job URL for attribution."""
    async with httpx.AsyncClient(timeout=30, follow_redirects=True,
            headers={"User-Agent": "ZAWEZO/0.2 personal job search"}) as client:
        response = await client.get("https://weworkremotely.com/remote-jobs.rss")
        response.raise_for_status()
    root = ET.fromstring(response.content)
    jobs = []
    for item in root.findall(".//item"):
        link = (item.findtext("link") or "").strip()
        title = (item.findtext("title") or "").strip()
        description = (item.findtext("description") or "").strip()
        company = (item.findtext("{http://purl.org/dc/elements/1.1/}creator") or "").strip()
        if " at " in title:
            title, title_company = title.rsplit(" at ", 1)
            company = company or title_company.strip()
        job = safe_job({"source_id": link, "title": title, "company": company or "We Work Remotely employer",
            "location": "Remote (eligibility varies)", "url": link, "apply_url": link,
            "description": description, "posted_at": (item.findtext("pubDate") or "").strip(),
            "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_himalayas(profile: dict[str, Any]) -> list[dict[str, str]]:
    """Search Himalayas by the selected role for worldwide-friendly remote jobs."""
    query = str(profile.get("label", "")).strip()
    if not query:
        return []
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get("https://himalayas.app/jobs/api/search", params={
            "q": query, "worldwide": "true", "sort": "recent", "page": 1,
        })
        response.raise_for_status()
        body: Any = response.json()
    items = body.get("jobs", []) if isinstance(body, dict) else []
    jobs = []
    for item in items:
        if not isinstance(item, dict):
            continue
        source_link = str(item.get("guid", ""))
        apply_link = str(item.get("applicationLink", ""))
        restrictions = item.get("locationRestrictions", [])
        location = "Worldwide remote" if not restrictions else "Remote: " + ", ".join(str(x) for x in restrictions)
        description = str(item.get("description", "") or item.get("excerpt", ""))
        job = safe_job({"source_id": source_link or apply_link, "title": str(item.get("title", "")),
            "company": str(item.get("companyName", "")), "location": location,
            "url": source_link, "apply_url": apply_link, "description": description,
            "posted_at": _as_iso(item.get("pubDate")), "expires_at": _as_iso(item.get("expiryDate")),
            "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_getonboard(profile: dict[str, Any]) -> list[dict[str, str]]:
    """Search Get on Board's public Latin America job API for one selected role."""
    query = str(profile.get("label", "")).strip()
    if not query:
        return []
    async with httpx.AsyncClient(timeout=30, follow_redirects=True,
            headers={"User-Agent": "ZAWEZO/0.2 personal job search"}) as client:
        response = await client.get("https://www.getonbrd.com/api/v0/search/jobs", params={
            "query": query, "per_page": 120, "page": 1, "lang": "en", "expand[]": "company",
        })
        response.raise_for_status()
        body: Any = response.json()
    resources = body.get("data", []) if isinstance(body, dict) else []
    included = body.get("included", []) if isinstance(body, dict) else []
    companies = {str(item.get("id")): item.get("attributes", {}) for item in included
        if isinstance(item, dict) and item.get("type") == "company"}
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(timespec="seconds")
    jobs = []
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        attributes = resource.get("attributes", {})
        if not isinstance(attributes, dict):
            continue
        links = attributes.get("links", {}) if isinstance(attributes.get("links"), dict) else {}
        resource_links = resource.get("links", {}) if isinstance(resource.get("links"), dict) else {}
        source_link = str(attributes.get("public_url", "") or links.get("public_url", "") or resource_links.get("public_url", ""))
        relationship = resource.get("relationships", {}).get("company", {}).get("data", {})
        company_data = attributes.get("company", {})
        if isinstance(company_data, dict) and company_data.get("attributes"):
            company_data = company_data["attributes"]
        if not company_data and isinstance(relationship, dict):
            company_data = companies.get(str(relationship.get("id")), {})
        company_name = company_data.get("name", "") if isinstance(company_data, dict) else str(company_data or "")
        location_value = attributes.get("location", "")
        if isinstance(location_value, dict):
            location_value = location_value.get("name", "") or ", ".join(str(x) for x in location_value.values() if x)
        location = str(location_value or attributes.get("location_regions", "") or attributes.get("location_cities", ""))
        if attributes.get("remote") and "remote" not in location.lower():
            location = f"{location} · Remote" if location else "Remote"
        description = str(attributes.get("description", "") or attributes.get("description_headline", ""))
        salary_min = attributes.get("salary_minimum")
        salary_max = attributes.get("salary_maximum")
        currency = str(attributes.get("salary_currency", "") or "")
        salary_parts = [str(value) for value in (salary_min, salary_max) if value is not None]
        salary = (" – ".join(salary_parts) + (f" {currency}" if currency else "")) if salary_parts else ""
        conditions = ", ".join(str(value) for value in (
            attributes.get("modality"), attributes.get("remote_zone"), attributes.get("seniority"),
        ) if value)
        job = safe_job({"source_id": str(resource.get("id", source_link)), "title": str(attributes.get("title", "")),
            "company": str(company_name), "location": location, "url": source_link, "apply_url": source_link,
            "salary": salary, "conditions": conditions, "description": description,
            "posted_at": str(attributes.get("published_at", "") or attributes.get("created_at", "")),
            "expires_at": expires_at, "email": ""})
        if job:
            jobs.append(job)
    return jobs


async def fetch_workable(company: str) -> list[dict[str, str]]:
    """Read Workable's published jobs account endpoint."""
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(f"https://www.workable.com/api/accounts/{company}", params={"details": "true"})
        response.raise_for_status()
        body: Any = response.json()
    items = body.get("jobs", []) if isinstance(body, dict) else []
    company_name = str(body.get("name", company)) if isinstance(body, dict) else company
    jobs = []
    for item in items:
        if not isinstance(item, dict) or item.get("state", "published") != "published":
            continue
        location = item.get("location", {})
        location_text = location.get("location_str", "") if isinstance(location, dict) else str(location)
        description = str(item.get("description", "") or item.get("description_plain", ""))
        link = str(item.get("url", ""))
        job = safe_job({"source_id": str(item.get("id", item.get("shortcode", link))),
            "title": str(item.get("title", item.get("full_title", ""))), "company": company_name,
            "location": location_text, "url": link,
            "apply_url": str(item.get("application_url", "") or item.get("shortlink", link)),
            "description": description, "posted_at": str(item.get("created_at", "")),
            "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


async def fetch_smartrecruiters(company: str) -> list[dict[str, str]]:
    """Read public SmartRecruiters board postings and their public detail records."""
    base = f"https://api.smartrecruiters.com/v1/companies/{company}/postings"
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(base, params={"limit": 100, "offset": 0})
        response.raise_for_status()
        body: Any = response.json()
        entries = body.get("content", []) if isinstance(body, dict) else []
        async def detail(entry: dict[str, Any]) -> dict[str, Any] | None:
            posting_id = str(entry.get("id", ""))
            if not posting_id:
                return entry
            result = await client.get(f"{base}/{posting_id}")
            result.raise_for_status()
            value: Any = result.json()
            return value if isinstance(value, dict) else entry
        details = await asyncio.gather(*(detail(entry) for entry in entries if isinstance(entry, dict)), return_exceptions=True)
    jobs = []
    for item in details:
        if not isinstance(item, dict):
            continue
        company_info, loc, ad = item.get("company", {}), item.get("location", {}), item.get("jobAd", {})
        sections = ad.get("sections", {}) if isinstance(ad, dict) else {}
        description = "\n\n".join(str(section.get("text", "")) for section in sections.values() if isinstance(section, dict)) if isinstance(sections, dict) else ""
        company_name = company_info.get("name", company) if isinstance(company_info, dict) else company
        location = ", ".join(str(loc.get(key, "")) for key in ("city", "region", "country") if loc.get(key)) if isinstance(loc, dict) else str(loc)
        if isinstance(loc, dict) and loc.get("remote"):
            location = f"{location} · Remote" if location else "Remote"
        link = str(item.get("applyUrl", "") or f"https://careers.smartrecruiters.com/{company}/{item.get('id', '')}")
        job = safe_job({"source_id": str(item.get("id", link)), "title": str(item.get("name", "")),
            "company": str(company_name), "location": location, "url": link, "apply_url": link,
            "description": description, "posted_at": str(item.get("releasedDate", "")),
            "email": contact_email(description)})
        if job:
            jobs.append(job)
    return jobs


def _as_iso(value: Any) -> str:
    if not value:
        return ""
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds")
        return str(value)
    except (ValueError, OverflowError, OSError):
        return ""


async def fetch_public_feed(provider: str) -> list[dict[str, str]]:
    """Fetch an openly documented aggregator feed; preserve source attribution links."""
    if provider not in PUBLIC_FEEDS:
        raise ValueError(f"Unsupported public feed: {provider}")
    async with httpx.AsyncClient(timeout=30, follow_redirects=True,
            headers={"User-Agent": "JobScout/0.1 (personal job-search assistant)"}) as client:
        response = await client.get(PUBLIC_FEEDS[provider])
        response.raise_for_status()
        body: Any = response.json()
    if provider == "arbeitnow":
        items = body.get("data", []) if isinstance(body, dict) else []
        jobs = [_normalize_arbeitnow(item) for item in items if isinstance(item, dict)]
    elif provider == "remoteok":
        items = body[1:] if isinstance(body, list) else []  # first object is feed metadata
        jobs = [_normalize_remoteok(item) for item in items if isinstance(item, dict)]
    else:
        items = body.get("jobs", []) if isinstance(body, dict) else []
        jobs = [_normalize_remotive(item) for item in items if isinstance(item, dict)]
    return [job for job in (safe_job(item) for item in jobs) if job]


def _normalize_arbeitnow(item: dict[str, Any]) -> dict[str, str]:
    link = str(item.get("url", ""))
    description = str(item.get("description", ""))
    return {"source_id": str(item.get("slug", link)), "title": str(item.get("title", "")),
        "company": str(item.get("company_name", "")), "location": str(item.get("location", "")),
        "url": link, "apply_url": link, "description": description,
        "posted_at": str(item.get("created_at", "")), "email": ""}


def _normalize_remoteok(item: dict[str, Any]) -> dict[str, str]:
    link = str(item.get("url", ""))
    return {"source_id": str(item.get("id", link)), "title": str(item.get("position", "")),
        "company": str(item.get("company", "")), "location": str(item.get("location", "Remote")),
        "url": link, "apply_url": str(item.get("apply_url", "") or link),
        "description": str(item.get("description", "")), "posted_at": str(item.get("date", "")), "email": ""}


def _normalize_remotive(item: dict[str, Any]) -> dict[str, str]:
    link = str(item.get("url", ""))
    return {"source_id": str(item.get("id", link)), "title": str(item.get("title", "")),
        "company": str(item.get("company_name", "")), "location": str(item.get("candidate_required_location", "Remote")),
        "url": link, "apply_url": link, "description": str(item.get("description", "")),
        "posted_at": str(item.get("publication_date", "")), "email": ""}
