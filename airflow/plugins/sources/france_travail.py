from __future__ import annotations
import logging
import os
import re
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

TOKEN_URL = "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
SEARCH_URL = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
PAGE_SIZE = 150  # maximum autorisé par l'API par appel

# Codes ROME (fiches métiers France Travail) des métiers data, interrogés en plus du mot-clé.
DATA_ROME = {
    "M1811": "Data engineer",
    "M1419": "Data analyst",
    "M1405": "Data scientist",
    "M1851": "Analyste décisionnel - Business Intelligence",
    "M1872": "Consultant décisionnel - Business Intelligence",
    "M1423": "Chief Data Officer",
    "M1868": "Architecte base de données",
    "M1889": "Ingénieur en intelligence artificielle",
}
EXTRA_PER_ROME = int(os.environ.get("FRANCE_TRAVAIL_EXTRA_PER_ROME", "150"))  # 1 page par code
MIN_DATA_MENTIONS = int(os.environ.get("FRANCE_TRAVAIL_MIN_DATA_MENTIONS", "2"))

# Codes ROME sans rapport avec la data (observés dans les collectes : >= 75 % hors périmètre).
NON_DATA_ROME = {
    "I1403",  # Technicien datacenter
    "F1117",  # Ingénieur d'étude CVC
    "F1201",  # Conducteur de travaux du bâtiment
    "D1407",  # Technico-commercial
    "K2503",  # Agent de prévention et de sécurité
    "I1309",  # Électricien de maintenance
    "M1816",  # Technicien réseaux informatiques et télécoms
}
DATA_TITLE = re.compile(
    r"\bdata\b|donn[ée]es?\b|\bbi\b|d[ée]cisionnel|analytics|\bia\b|\bai\b|intelligence artificielle|artificial intelligence|machine learning"
    r"|\bml\b|big ?data|\betl\b|dataviz|power ?bi|scientist|statisti|\bsql\b|database|talend|informatica|\bdba\b|sgbd"
    r"|business intelligence|master data|databricks|snowflake|\bllm\b|genai|mlops|deep learning",
    re.IGNORECASE,
)
# Mentions data dans la description (contrôle des offres issues des recherches ROME).
DATA_DESC = re.compile(
    r"\bdata\b|donn[ée]es|\bsql\b|\betl\b|\belt\b|power ?bi|tableau de bord|dashboard|entrep[oô]t de donn"
    r"|data ?warehouse|data ?lake|spark|airflow|\bdbt\b|databricks|snowflake|bigquery|machine learning"
    r"|intelligence artificielle|\bia\b|\bllm\b|python|mod[ée]lisation|reporting|d[ée]cisionnel|business intelligence",
    re.IGNORECASE,
)
NOISE_TITLE = re.compile(r"data ?cent(?:er|re)|datacenter|data entry|saisie", re.IGNORECASE)
DATA_ROLE = re.compile(r"data (?:engineer|analyst|scientist|architect|manager|owner|steward)|ingénieure? data|analyste", re.IGNORECASE)


def _is_obvious_noise(offer: dict) -> bool:
    title = offer.get("intitule") or ""
    if NOISE_TITLE.search(title) and not DATA_ROLE.search(title):
        return True
    return offer.get("romeCode") in NON_DATA_ROME and not DATA_TITLE.search(title)


def _is_data_offer(offer: dict) -> bool:
    if DATA_TITLE.search(offer.get("intitule") or ""):
        return True
    return len(DATA_DESC.findall(offer.get("description") or "")) >= MIN_DATA_MENTIONS


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _get_access_token() -> str:
    client_id = os.environ["FRANCE_TRAVAIL_CLIENT_ID"]
    client_secret = os.environ["FRANCE_TRAVAIL_CLIENT_SECRET"]
    scope = os.environ.get("FRANCE_TRAVAIL_SCOPE", "api_offresdemploiv2 o2dsoffre")

    if not client_id or not client_secret:
        raise RuntimeError(
            "FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET manquants. "
            "Créez une application sur https://francetravail.io et renseignez le fichier .env"
        )

    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": scope,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    response.raise_for_status()
    
    try:
        return response.json()["access_token"]
    except (ValueError, KeyError) as exc:
        raise RuntimeError(
            "France Travail : réponse inattendue du serveur d'authentification "
            f"(HTTP {response.status_code}, type « {response.headers.get('Content-Type', '?')} », "
            f"début : {response.text[:300]!r}). Service probablement en maintenance, "
            "ou identifiants refusés : relancer plus tard / vérifier le .env."
        ) from exc


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_page(token: str, start: int, end: int, params: dict) -> tuple[list[dict], int | None]:
    headers = {"Authorization": f"Bearer {token}"}
    query = dict(params)
    query["range"] = f"{start}-{end}"

    response = requests.get(SEARCH_URL, headers=headers, params=query, timeout=20)

    # 206 = pagination partielle (comportement normal de cette API), 200 = tout reçu
    if response.status_code not in (200, 206):
        response.raise_for_status()

    data = response.json()
    offers = data.get("resultats", [])

    content_range = response.headers.get("Content-Range")  # ex: "offres 0-149/1234"
    total = None
    if content_range and "/" in content_range:
        try:
            total = int(content_range.split("/")[-1])
        except ValueError:
            total = None

    return offers, total


def collect(max_offers: int | None = 1500, **search_params: Any) -> list[dict]:
    token = _get_access_token()
    offers = _collect_query(token, max_offers, search_params)
    by_id = {o.get("id"): o for o in offers}
    logger.info("France Travail : %d offres par mot-clé %s", len(offers), search_params)


    for code, label in DATA_ROME.items():
        extra = _collect_query(token, EXTRA_PER_ROME, {"codeROME": code})
        new = [o for o in extra if o.get("id") not in by_id]
        data_new = [o for o in new if _is_data_offer(o)]
        by_id.update({o.get("id"): o for o in data_new})
        logger.info("France Travail : code ROME %s (%s) : %d offres, %d nouvelles, %d ajoutées "
                    "(%d écartées : ni titre ni description data)",
                    code, label, len(extra), len(new), len(data_new), len(new) - len(data_new))

    
    all_offers = list(by_id.values())
    kept = [o for o in all_offers if not _is_obvious_noise(o)]
    logger.info("France Travail : %d offres conservées, %d écartées (data center, saisie, code ROME non data)",
                len(kept), len(all_offers) - len(kept))
    return kept


def _collect_query(token: str, max_offers: int | None, search_params: dict) -> list[dict]:
    all_offers: list[dict] = []
    start = 0

    while True:
        end = start + PAGE_SIZE - 1
        offers, total = _fetch_page(token, start, end, search_params)

        if not offers:
            break

        all_offers.extend(offers)
        logger.info("France Travail : %d offres récupérées (total cumulé : %d)", len(offers), len(all_offers))

        if max_offers and len(all_offers) >= max_offers:
            all_offers = all_offers[:max_offers]
            break
        if total is not None and end + 1 >= total:
            break

        start += PAGE_SIZE

    return all_offers