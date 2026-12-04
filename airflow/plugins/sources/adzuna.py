from __future__ import annotations
import logging
import re
import os
from datetime import date
import requests
from tenacity import retry, stop_after_attempt, wait_exponential
logger = logging.getLogger(__name__)

BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
RESULTS_PER_PAGE = 50  # maximum autorisé par Adzuna
MIN_POSTED_DATE = date.fromisoformat(os.environ.get("MIN_POSTED_DATE", "2026-01-01"))
DATA_TITLE = re.compile(r"\bdata\b|donn[ée]es?\b|\bbi\b|d[ée]cisionnel|analytics|\bia\b|\bai\b|intelligence artificielle|machine learning|\bml\b|big ?data|\betl\b|dataviz|power ?bi|scientist|statisti|\bsql\b|mlops|\bllm|database|talend|informatica|\bdba\b|dbre|sgbd|postgres|mongodb|clickhouse|\bnlp\b|gen ?ai|computer vision|vision par ordinateur|deep learning|business intelligence|\bqlik|\btableau\b|master data|semarchy|\bebx\b|\brgpd\b|\bgdpr\b|\bdpo\b|dataops|dataiku|snowflake|databricks|spark|hadoop|kafka", re.IGNORECASE)


def _max_days_old() -> int:
    return max(1, (date.today() - MIN_POSTED_DATE).days + 1)


def _posted_since_min_date(offer: dict) -> bool:
    created = (offer.get("created") or "")[:10]
    try:
        return date.fromisoformat(created) >= MIN_POSTED_DATE
    except ValueError:
        return True  # date absente ou illisible : on garde, la couche Silver tranchera


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_page(country: str, page: int, app_id: str, app_key: str, extra_params: dict) -> list[dict]:
    url = BASE_URL.format(country=country, page=page)
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": RESULTS_PER_PAGE,
        "content-type": "application/json",
        **extra_params,
    }
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    return response.json().get("results", [])


def collect(max_offers: int | None = 1500, **search_params) -> list[dict]:
    app_id = os.environ["ADZUNA_APP_ID"]
    app_key = os.environ["ADZUNA_APP_KEY"]
    country = os.environ.get("ADZUNA_COUNTRY", "fr")

    if not app_id or not app_key:
        raise RuntimeError(
            "ADZUNA_APP_ID / ADZUNA_APP_KEY manquants. "
            "Créez un compte sur https://developer.adzuna.com et renseignez le fichier .env"
        )

    # Offres publiées depuis MIN_POSTED_DATE, tri par pertinence (défaut de l'API).
    # Les valeurs passées explicitement à collect() restent prioritaires.
    search_params = {"max_days_old": _max_days_old(), **search_params}
    logger.info("Adzuna : offres publiées depuis le %s (max_days_old=%s)",
                MIN_POSTED_DATE, search_params["max_days_old"])

    all_offers: list[dict] = []
    page = 1
    max_pages = 2 * -(-(max_offers or 5000) // RESULTS_PER_PAGE)

    while page <= max_pages:
        offers = _fetch_page(country, page, app_id, app_key, search_params)
        if not offers:
            break

        kept = [o for o in offers if _posted_since_min_date(o)]
        if len(kept) < len(offers):
            logger.info("Adzuna : %d offres antérieures au %s écartées", len(offers) - len(kept), MIN_POSTED_DATE)
        relevant = [o for o in kept if DATA_TITLE.search(o.get("title") or "")]
        if len(relevant) < len(kept):
            logger.info("Adzuna : %d offres sans terme data dans le titre écartées", len(kept) - len(relevant))
        kept = relevant
        all_offers.extend(kept)
        logger.info("Adzuna : page %d, %d offres récupérées (total cumulé : %d)", page, len(offers), len(all_offers))

        if max_offers and len(all_offers) >= max_offers:
            all_offers = all_offers[:max_offers]
            break

        page += 1

    return all_offers