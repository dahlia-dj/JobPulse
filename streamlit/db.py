
from __future__ import annotations
import os
import numpy as np
import pandas as pd
import psycopg2
import streamlit as st

CACHE_TTL = 600

MIN_SKILLS_OFFRE = 3                                     
DENOM_MIN = 5                                           
SEUILS = {"Très bonne": 60, "Bonne": 40, "Partielle": 25}
INCONNU = "Non renseignée"                               


def _connect():
    return psycopg2.connect(
        host=os.environ.get("POSTGRES_DWH_HOST") or "postgres",
        port=int(os.environ.get("POSTGRES_DWH_PORT") or 5432),
        dbname=os.environ.get("POSTGRES_DWH_DB") or "job_offers_dwh",
        user=os.environ.get("POSTGRES_DWH_USER") or "pfe_admin",
        password=os.environ.get("POSTGRES_DWH_PASSWORD", ""),
        connect_timeout=5,
        options="-c default_transaction_read_only=on",
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(sql, params or {})
        cols = [c.name for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


# ------------------------------------------------------------------ jointures et filtres SQL
BASE_FROM = """
FROM gold.fact_job_offer f
JOIN gold.dim_job_family jf ON jf.job_family_key = f.job_family_key
JOIN gold.dim_location l    ON l.location_key = f.location_key
JOIN gold.dim_contract ct   ON ct.contract_key = f.contract_key
JOIN gold.dim_experience e  ON e.experience_key = f.experience_key
JOIN gold.dim_source s      ON s.source_key = f.source_key
JOIN gold.dim_company c     ON c.company_key = f.company_key
JOIN gold.dim_date dp       ON dp.date_key = f.date_posted_key
JOIN gold.dim_date ls       ON ls.date_key = f.last_seen_key
"""
# Filtres appliqués en SQL : contrat, expérience, source (métier et région : en Python).
FILTRE_SQL = """
WHERE jf.in_scope
  AND (%(contrats)s::text[]    IS NULL OR ct.contract_label  = ANY(%(contrats)s))
  AND (%(experiences)s::text[] IS NULL OR e.experience_label = ANY(%(experiences)s))
  AND (%(sources)s::text[]     IS NULL OR s.source_name      = ANY(%(sources)s))
"""
SANS_ADZUNA = "s.source_code <> 'adzuna'"
DERNIERE_COLLECTE = "(SELECT max(first_seen_key) FROM gold.fact_job_offer)"

COLONNES_OFFRE = f"""
    f.offer_id, f.title, c.company_name, l.city, l.region,
    ct.contract_type, ct.contract_label, e.experience_label, jf.job_family_label,
    f.salary_annual_min, f.salary_annual_max, f.salary_annual_avg,
    dp.full_date AS date_publication, ls.full_date AS vue_le,
    f.url, s.source_name, f.is_active, f.is_merged,
    f.first_seen_key = {DERNIERE_COLLECTE} AS nouvelle,
    ARRAY(SELECT sk.skill_name FROM gold.bridge_offer_skill b JOIN gold.dim_skill sk USING (skill_key)
          WHERE b.offer_key = f.offer_key ORDER BY sk.skill_name) AS competences
"""


def filtres(contrats=None, experiences=None, sources=None) -> dict:
    val = lambda x: sorted(x) if x else None
    return {"contrats": val(contrats), "experiences": val(experiences), "sources": val(sources)}


def _offres(df: pd.DataFrame) -> pd.DataFrame:
    for col in ("salary_annual_min", "salary_annual_max", "salary_annual_avg"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["competences"] = df["competences"].apply(lambda x: list(x) if x is not None else [])
    df["offer_id"] = df["offer_id"].str.strip()
    return df


def skills() -> list[str]:
    return query("SELECT skill_name FROM gold.dim_skill ORDER BY skill_name")["skill_name"].tolist()


def filter_values() -> dict[str, list[str]]:
    q = lambda sql, p=None: query(sql, p).iloc[:, 0].tolist()
    return {
        "metiers": q("SELECT job_family_label FROM gold.dim_job_family WHERE in_scope ORDER BY job_family_label"),
        "regions": q("SELECT DISTINCT region FROM gold.dim_location WHERE region <> %(x)s ORDER BY region",
                     {"x": INCONNU}),
        "contrats": q("SELECT DISTINCT contract_label FROM gold.dim_contract ORDER BY contract_label"),
        "experiences": q("SELECT experience_label FROM gold.dim_experience ORDER BY sort_order"),
        # Adzuna n'alimente pas le Matcher : inutile de le proposer comme filtre
        "sources": q("SELECT source_name FROM gold.dim_source WHERE source_code <> 'adzuna' ORDER BY source_key"),
    }


def last_update():
    df = query("SELECT max(run_at) AS run_at FROM gold.etl_runs")
    return df.iloc[0, 0] if not df.empty else None



def offres_analysables(p: dict) -> pd.DataFrame:
    sql = f"""SELECT {COLONNES_OFFRE} {BASE_FROM} {FILTRE_SQL}
              AND f.is_active AND {SANS_ADZUNA} AND f.skills_count >= %(min_sk)s"""
    return _offres(query(sql, {**p, "min_sk": MIN_SKILLS_OFFRE}))


def marche_par_region(p: dict, metiers: list[str] | None) -> pd.DataFrame:
    sql = f"""SELECT l.region, COUNT(*) AS offres,
                     COUNT(f.salary_annual_avg) AS avec_salaire,
                     PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.salary_annual_avg) AS salaire_median,
                     COUNT(*) FILTER (WHERE ct.contract_type = 'CDI') AS cdi
              {BASE_FROM} {FILTRE_SQL} AND f.is_active
              AND (%(metiers)s::text[] IS NULL OR jf.job_family_label = ANY(%(metiers)s))
              GROUP BY l.region"""
    df = query(sql, {**p, "metiers": sorted(metiers) if metiers else None})
    df["salaire_median"] = pd.to_numeric(df["salaire_median"], errors="coerce")
    return df


def offres_par_id(ids: list[str]) -> pd.DataFrame:
    if not ids:
        return pd.DataFrame()
    sql = f"SELECT {COLONNES_OFFRE} {BASE_FROM} WHERE f.offer_id = ANY(%(ids)s)"
    return _offres(query(sql, {"ids": sorted(ids)}))


def _communes(competences: pd.Series, profil: set[str]) -> np.ndarray:
    return competences.apply(lambda c: len(profil.intersection(c))).to_numpy(dtype=float)


def _denominateur(competences: pd.Series) -> np.ndarray:
    return np.maximum(competences.apply(len).to_numpy(dtype=float), DENOM_MIN)


def scorer(df: pd.DataFrame, profil: list[str]) -> pd.DataFrame:
    out = df.copy()
    if out.empty:
        return out.assign(nb_communes=pd.Series(dtype=int), nb_demandees=pd.Series(dtype=int),
                          score=pd.Series(dtype=float))
    nc = _communes(out["competences"], set(profil))
    out["nb_communes"] = nc.astype(int)
    out["nb_demandees"] = out["competences"].apply(len)
    out["score"] = 100 * nc / _denominateur(out["competences"])
    return out


def gains(df: pd.DataFrame, profil: list[str], seuil: float, candidates: list[str]) -> dict[str, int]:
    if df.empty:
        return {s: 0 for s in candidates}
    nc = _communes(df["competences"], set(profil))
    den = _denominateur(df["competences"])
    avant = int((100 * nc / den >= seuil).sum())
    res = {}
    for s in candidates:
        a_la_comp = df["competences"].apply(lambda c: s in c).to_numpy(dtype=float)
        res[s] = int((100 * (nc + a_la_comp) / den >= seuil).sum()) - avant
    return res


def demande_competences(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["competence", "pourcentage"])
    counts = df["competences"].explode().dropna().value_counts().head(n)
    return pd.DataFrame({"competence": counts.index, "pourcentage": 100 * counts.to_numpy() / len(df)})