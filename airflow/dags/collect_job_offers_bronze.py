from __future__ import annotations
import logging
from datetime import datetime, timedelta
from airflow.datasets import Dataset
from airflow.decorators import dag, task
from airflow.exceptions import AirflowSkipException

logger = logging.getLogger(__name__)

default_args = {
    "owner": "pfe-data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

# Mot-clé métier du projet : on ne collecte que les offres liées à la data.
JOB_KEYWORD = "data"


BRONZE_DATASET = Dataset("s3://job-offers-bronze/snapshots")


@dag(
    dag_id="collect_job_offers",
    description="Collecte quotidienne des offres d'emploi data vers la couche Bronze (MinIO)",
    schedule="0 6 * * *",  # tous les jours à 06h00
    start_date=datetime(2026, 9, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["pfe", "collecte", "bronze"],
)
def collect_job_offers():

    @task
    def extract_france_travail() -> list[dict]:
        from sources import france_travail

        # France Travail : le mot-clé se transmet via le paramètre "motsCles"
        offers = france_travail.collect(max_offers=1000, motsCles=JOB_KEYWORD)
        logger.info("France Travail : %d offres extraites (mot-clé: %s).", len(offers), JOB_KEYWORD)
        return offers

    @task
    def extract_adzuna() -> list[dict]:
        from sources import adzuna
        offers = adzuna.collect(max_offers=2000, what=JOB_KEYWORD)
        logger.info("Adzuna : %d offres extraites (mot-clé: %s).", len(offers), JOB_KEYWORD)
        return offers

    @task
    def extract_hellowork() -> list[dict]:
        from sources import hellowork
        offers = hellowork.collect(max_offers=500, keyword=JOB_KEYWORD)
        logger.info("HelloWork : %d offres extraites (mot-clé: %s).", len(offers), JOB_KEYWORD)
        return offers

    @task
    def extract_freework() -> list[dict]:
        from sources import freework
        offers = freework.collect(max_offers=500, keyword=JOB_KEYWORD)
        logger.info("Free-Work : %d offres extraites (mot-clé: %s).", len(offers), JOB_KEYWORD)
        return offers

    @task
    def validate(source_name: str, offers: list[dict]) -> list[dict]:
        if not offers:
            raise AirflowSkipException(f"Aucune offre reçue pour {source_name}, chargement ignoré.")
        logger.info("Validation OK pour %s : %d offres.", source_name, len(offers))
        return offers

    @task
    def load_to_bronze(source_name: str, offers: list[dict]) -> str:
        import os

        from storage.minio_client import write_json

        bucket = os.environ["MINIO_BUCKET_BRONZE"]
        object_key = write_json(bucket, source_name, offers)
        return object_key

   
    @task(outlets=[BRONZE_DATASET], trigger_rule="all_done")
    def collection_done() -> None:
        logger.info("Collecte terminée : Bronze mis à jour, déclenchement de la couche Silver.")

    # France Travail
    ft_offers = extract_france_travail()
    ft_validated = validate.override(task_id="validate_france_travail")("france_travail", ft_offers)
    ft_loaded = load_to_bronze.override(task_id="load_france_travail_to_bronze")("france_travail", ft_validated)

    # Adzuna
    adzuna_offers = extract_adzuna()
    adzuna_validated = validate.override(task_id="validate_adzuna")("adzuna", adzuna_offers)
    adzuna_loaded = load_to_bronze.override(task_id="load_adzuna_to_bronze")("adzuna", adzuna_validated)

    # HelloWork
    hellowork_offers = extract_hellowork()
    hellowork_validated = validate.override(task_id="validate_hellowork")("hellowork", hellowork_offers)
    hellowork_loaded = load_to_bronze.override(task_id="load_hellowork_to_bronze")("hellowork", hellowork_validated)

    # Free-Work
    freework_offers = extract_freework()
    freework_validated = validate.override(task_id="validate_freework")("freework", freework_offers)
    freework_loaded = load_to_bronze.override(task_id="load_freework_to_bronze")("freework", freework_validated)

    [ft_loaded, adzuna_loaded, hellowork_loaded, freework_loaded] >> collection_done()


collect_job_offers()