#  JobPulse — Plateforme Big Data de collecte et d'analyse des offres d'emploi

PFE Master 2 Data Engineering. Pipeline : Collecte (France Travail et Adzuna
par API, HelloWork et Free-Work par scraping) → Bronze (JSON dans MinIO) →
Silver (PySpark + spaCy, Parquet dans MinIO) → Gold (schéma en étoile dans
PostgreSQL) → Restitution (rapport Power BI et application Streamlit).

Les trois DAG Airflow s'enchaînent chaque jour : `collect_job_offers` démarre à
06:00, puis `silver_job_offers` et `gold_job_offers` sont déclenchés
automatiquement par des Datasets Airflow, dès que l'étape précédente a réussi.

## 1. Prérequis

- Docker et Docker Compose v2 (`docker compose version`)
- Un compte développeur [France Travail](https://francetravail.io) (client_id / client_secret)
- Un compte développeur [Adzuna](https://developer.adzuna.com) (app_id / app_key)

HelloWork et Free-Work ne demandent pas de clé : ils sont lus par scraping, à
débit limité (SCRAPE_DELAY_SECONDS) et avec un User-Agent explicite
(SCRAPER_USER_AGENT).

## 2. Installation

```bash
# 1. Copier le fichier d'environnement et le compléter
cp .env.example .env

# 2. Générer une clé Fernet pour Airflow et la coller dans .env
python3 scripts/generate_fernet_key.py
# copier le résultat dans AIRFLOW__CORE__FERNET_KEY= (dans .env)

# 3. (Linux/Mac uniquement) renseigner votre UID pour éviter les problèmes
#    de permissions sur les volumes montés
echo "AIRFLOW_UID=$(id -u)" >> .env


# 4. Renseigner dans .env :
#    - POSTGRES_PASSWORD, MINIO_ROOT_PASSWORD, AIRFLOW_ADMIN_PASSWORD
#    - FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET
#    - ADZUNA_APP_ID / ADZUNA_APP_KEY
#    - SCRAPER_USER_AGENT

# 5. Construire et démarrer tous les services
docker compose up --build -d

# 6. Suivre le démarrage (le premier lancement prend quelques minutes :
#    build de l'image Airflow, migration de la base, création des buckets)
docker compose logs -f airflow-init
```

## 3. Accès aux interfaces

| Service            | URL                          | Identifiants                          |
|---------------------|-------------------------------|----------------------------------------|
| Airflow             | http://localhost:8080        | `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD`(.env) |
| Console MinIO       | http://localhost:9001        |`MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` (.env) |
| PostgreSQL (DWH)    | localhost:5432 (BD `job_offers_dwh`) |`POSTGRES_USER` / `POSTGRES_PASSWORD` (.env) |
| Application JobPulse (Streamlit) | http://localhost:8501 | aucun |

## 4. Vérifier que tout fonctionne

```bash
# Tous les conteneurs doivent être "healthy" ou "running"
docker compose ps

# Les 2 buckets doivent apparaître dans la console MinIO (http://localhost:9001) :
#   - job-offers-bronze
#   - job-offers-silver

# Les tables du schéma Gold doivent exister (remplacer <POSTGRES_USER>) :
docker compose exec postgres psql -U <POSTGRES_USER> -d job_offers_dwh -c "\dt gold.*"
```

## 5. Lancer la collecte

Dans l'interface Airflow (http://localhost:8080), activer les trois DAG, puis
déclencher manuellement *collect_job_offers* (sinon, il démarre à 06:00 du matin).:

* *Collecte (Bronze).* Quatre branches parallèles, une par source :
   extraction, validation, puis écriture dans MinIO. Une source en échec
   n'empêche pas les trois autres.

  ``` 
   job-offers-bronze/
   ├── france_travail/date=AAAA-MM-JJ/france_travail_AAAAMMJJ_HHMMSS.json
   ├── adzuna/date=AAAA-MM-JJ/adzuna_AAAAMMJJ_HHMMSS.json
   ├── hellowork/date=AAAA-MM-JJ/hellowork_AAAAMMJJ_HHMMSS.json
   └── freework/date=AAAA-MM-JJ/freework_AAAAMMJJ_HHMMSS.json
   ```

* *Silver.* silver_job_offers démarre tout seul à la fin de la collecte.
   Il lit tout le Bronze, nettoie, dédoublonne, enrichit (spaCy), calcule le
   score de pertinence data et écrit :
   - job-offers-silver/job_offers/ : les offres retenues (Parquet) ;
   - job-offers-silver/rejected/hors_perimetre/ : les offres écartées, avec leur motif ;
   - job-offers-silver/_reports/quality_report.json : le rapport qualité.

* *Gold.* Quand le contrôle qualité Silver réussit, gold_job_offers se
   lance : le Parquet est transformé en schéma en étoile et chargé dans
   PostgreSQL (job_offers_dwh, schéma gold), en une seule transaction.

* Vérifier le chargement :

   ```bash
   docker compose exec postgres psql -U <POSTGRES_USER> -d job_offers_dwh -c "SELECT * FROM gold.etl_runs ORDER BY run_id DESC LIMIT 3;"
   

L'application Streamlit (http://localhost:8501) lit ces tables Gold en lecture
seule : elle fonctionne dès que `gold_job_offers` a tourné une première fois.


## 6. Structure du projet

```
.
├── docker-compose.yml              # Orchestration des services
├── .env.example                    # Modèle de variables d'environnement
├── airflow/
│   ├── Dockerfile                  # Image Airflow et dépendances Python/Spark
│   ├── requirements.txt
│   ├── dags/
│   │   ├── collect_job_offers_bronze.py # DAG collect_job_offers (Bronze)
│   │   ├── bronze_to_silver.py          # DAG silver_job_offers (Silver)
│   │   └── silver_to_gold.py            # DAG gold_job_offers (Gold)
│   ├── plugins/
│   │   ├── .airflowignore              # Empêche Airflow de charger silver/ et gold/ comme plugins
│   │   ├── sources/                    # Connecteurs France Travail, Adzuna, HelloWork, Free-Work
│   │   ├── storage/
│   │   │   └── minio_client.py         # Écriture JSON vers MinIO (Bronze)
│   │   ├── silver/                     # Parsing, nettoyage, dédoublonnage, enrichissement spaCy
│   │   └── gold/                       # DDL SQL, modèle en étoile PySpark, chargement PostgreSQL
│   └── logs/
├── postgres/
│   └── init/                       # Scripts exécutés au premier démarrage de PostgreSQL
│       ├── 01_create_dwh_database.sh   # Crée la base job_offers_dwh
│       └── 02_create_gold_schema.sh    # Crée les schémas gold et gold_staging
├── streamlit/                      # Application JobPulse (Streamlit)
│   ├── app.py                      # Pages Mon Profil Matcher et Mes favoris
│   ├── db.py                       # Requêtes SQL en lecture seule (schéma gold) et calcul de score
│   ├── cv.py                       # Lecture d'un CV PDF en mémoire et extraction de compétences
│   ├── assets/                     # Logo
│   ├── .streamlit/config.toml      # Thème sombre et limite d'upload CV (5 Mo)
│   ├── requirements.txt
│   └── Dockerfile
└── scripts/
    └── generate_fernet_key.py
```

## 7. Limites connues

 * Exécution locale : la collecte tourne sur un poste local ; les jours où la machine est éteinte, aucune collecte n'a lieu.
 * Troncature Adzuna : Adzuna limite ses descriptions à 500 caractères, ses offres sont donc exclues des analyses de compétences.
 * Sécurité : les points à durcir avant un déploiement hors environnement local (comptes PostgreSQL et MinIO dédiés, restriction des ports, HTTPS) sont détaillés dans la partie 11 du rapport.


