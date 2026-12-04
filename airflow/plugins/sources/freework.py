from __future__ import annotations
import json
import logging
import math
import os
import re
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

BASE_URL = "https://www.free-work.com"
SEARCH_URL = f"{BASE_URL}/fr/tech-it/jobs"
OFFER_PATH = "/job-mission/"
MAX_PAGES = 100  
REQUEST_TIMEOUT_SECONDS = 30
LINK_OVERFETCH_RATIO = 1.2
MAX_SKIPPED_RATIO = 0.5


SCRAPER_USER_AGENT = os.environ.get("SCRAPER_USER_AGENT") or (
    "Mozilla/5.0 (compatible; PFE-DataEngineering-Bot/1.0; usage academique)"
)
SCRAPE_DELAY_SECONDS = float(os.environ.get("SCRAPE_DELAY_SECONDS") or "3")


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10), reraise=True)
def _get(url: str, params: dict | None = None) -> requests.Response:
    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": SCRAPER_USER_AGENT},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response


def _extract_offer_links(html: str) -> list[str]:
    links: list[str] = []
    for href in re.findall(r'href="([^"#?]+)', html):
        if OFFER_PATH in href:
            full = urljoin(BASE_URL, href)
            if full not in links:
                links.append(full)
    return links


def _extract_job_posting_jsonld(soup: BeautifulSoup) -> dict | None:
    for script in soup.find_all("script", type="application/ld+json"):
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
        except (json.JSONDecodeError, TypeError):
            continue

        candidates = data if isinstance(data, list) else [data]
        for candidate in candidates:
            if isinstance(candidate, dict) and candidate.get("@type") == "JobPosting":
                return candidate
    return None


def _clean_html_text(raw: str | None) -> str:
    if not raw:
        return ""
    return BeautifulSoup(raw, "html.parser").get_text(separator=" ", strip=True)


def _format_location(job_location) -> str:
    if isinstance(job_location, list):
        job_location = job_location[0] if job_location else None
    if not isinstance(job_location, dict):
        return "N/A"
    address = job_location.get("address")
    if not isinstance(address, dict):
        return "N/A"
    parts = (address.get("addressLocality"), address.get("addressRegion"), address.get("addressCountry"))
    return ", ".join(str(p) for p in parts if p and isinstance(p, str)) or "N/A"


def _fetch_offer_details(link: str) -> dict | None:
    try:
        response = _get(link)
    except requests.RequestException as exc:
        logger.warning("Free-Work : échec requête page détail %s (%s)", link, exc)
        return None

    soup = BeautifulSoup(response.text, "lxml")
    job_posting = _extract_job_posting_jsonld(soup)

    if not job_posting:
        logger.warning(
            "Free-Work : offre ignorée, pas de bloc JSON-LD JobPosting (offre expirée ou supprimée probable) : %s",
            link,
        )
        return None

    details = {
        "title": job_posting.get("title") or "N/A",
        "company": "N/A",
        "description": _clean_html_text(job_posting.get("description")),
        "location": _format_location(job_posting.get("jobLocation")),
        "contract_type": job_posting.get("employmentType") or "N/A",
        "date_posted": job_posting.get("datePosted"),
        "valid_through": job_posting.get("validThrough"),
        "salary": None,
    }

    hiring_org = job_posting.get("hiringOrganization")
    if isinstance(hiring_org, dict):
        details["company"] = hiring_org.get("name") or "N/A"

    base_salary = job_posting.get("baseSalary")
    if isinstance(base_salary, (dict, list)):
        details["salary"] = base_salary

    return details


def _collect_links(max_offers: int | None, keyword: str) -> list[str]:
    all_links: list[str] = []
    seen: set[str] = set()

    for page_number in range(1, MAX_PAGES + 1):
        logger.info("Free-Work : liste, page %d", page_number)
        try:
            response = _get(SEARCH_URL, params={"query": keyword, "page": page_number})
        except requests.RequestException as exc:
            if page_number == 1:
                # Rien collecté du tout : on échoue visiblement plutôt que de
                # renvoyer une liste vide silencieuse (ex. blocage 403/429).
                raise
            logger.warning("Free-Work : arrêt à la page %d (%s), on garde ce qui est collecté.", page_number, exc)
            break

        new_links = [link for link in _extract_offer_links(response.text) if link not in seen]
        if not new_links:
            logger.info("Free-Work : aucune nouvelle offre à la page %d, fin de la liste.", page_number)
            break

        seen.update(new_links)
        all_links.extend(new_links)
        logger.info("Free-Work : %d nouvelles offres (total cumulé : %d)", len(new_links), len(all_links))

        if max_offers and len(all_links) >= max_offers:
            return all_links[:max_offers]

        time.sleep(SCRAPE_DELAY_SECONDS)  # respect du site, pas de rafale de requêtes

    return all_links


def collect(max_offers: int | None = 1500, keyword: str = "data") -> list[dict]:
    link_limit = math.ceil(max_offers * LINK_OVERFETCH_RATIO) if max_offers else None
    links = _collect_links(link_limit, keyword)
    logger.info("Free-Work : %d liens collectés, récupération des détails (JSON-LD)...", len(links))

    all_offers: list[dict] = []
    skipped = 0
    for link in links:
        details = _fetch_offer_details(link)
        if details is None:
            skipped += 1
        else:
            all_offers.append({**details, "link": link})

        processed = len(all_offers) + skipped
        if processed % 50 == 0:
            logger.info("Free-Work : %d pages détail visitées (%d offres, %d ignorées)", processed, len(all_offers), skipped)

        if max_offers and len(all_offers) >= max_offers:
            break

        time.sleep(SCRAPE_DELAY_SECONDS)  # respect du site, une requête à la fois

    processed = len(all_offers) + skipped
    logger.info(
        "Free-Work : %d offres conservées, %d ignorées (expirées ou sans JobPosting) sur %d pages détail visitées.",
        len(all_offers), skipped, processed,
    )
    if processed and skipped / processed > MAX_SKIPPED_RATIO:
        raise RuntimeError(
            f"Free-Work : {skipped}/{processed} pages sans JobPosting (> {MAX_SKIPPED_RATIO:.0%}) : "
            "le balisage du site a probablement changé, collecte annulée."
        )

    return all_offers