from __future__ import annotations
import re
from .parsing import norm_text, unaccent


SKILL_CATALOG: dict[str, tuple[str, list[str]]] = {
    # Langages
    "Python": ("LANGAGE", ["python", "python3"]),
    "SQL": ("LANGAGE", ["sql", "t-sql", "tsql", "pl/sql", "plsql"]),
    "Java": ("LANGAGE", ["java"]),
    "Scala": ("LANGAGE", ["scala"]),
    "R": ("LANGAGE", ["langage r", "rstudio", "r studio", "r shiny"]),
    "JavaScript": ("LANGAGE", ["javascript", "typescript"]),
    "C++": ("LANGAGE", ["c++"]),
    "C#": ("LANGAGE", ["c#"]),
    "Go": ("LANGAGE", ["golang", "langage go"]),
    "Bash": ("LANGAGE", ["bash", "shell scripting", "scripts shell"]),
    "VBA": ("LANGAGE", ["vba"]),
    "DAX": ("LANGAGE", ["dax"]),
    "SAS": ("LANGAGE", ["sas viya", "sas base", "sas enterprise guide", "programmation sas"]),
    # Bases de données
    "PostgreSQL": ("BASE_DE_DONNEES", ["postgresql", "postgres"]),
    "MySQL": ("BASE_DE_DONNEES", ["mysql", "mariadb"]),
    "SQL Server": ("BASE_DE_DONNEES", ["sql server", "mssql", "ms sql"]),
    "Oracle": ("BASE_DE_DONNEES", ["oracle"]),
    "MongoDB": ("BASE_DE_DONNEES", ["mongodb", "mongo db"]),
    "NoSQL": ("BASE_DE_DONNEES", ["nosql"]),
    "Cassandra": ("BASE_DE_DONNEES", ["cassandra"]),
    "Neo4j": ("BASE_DE_DONNEES", ["neo4j"]),
    "Redis": ("BASE_DE_DONNEES", ["redis"]),
    "Elasticsearch": ("BASE_DE_DONNEES", ["elasticsearch", "elastic search", "opensearch"]),
    "ClickHouse": ("BASE_DE_DONNEES", ["clickhouse"]),
    # Big Data
    "Spark": ("BIG_DATA", ["spark", "pyspark", "apache spark", "spark sql"]),
    "Hadoop": ("BIG_DATA", ["hadoop", "hdfs"]),
    "Hive": ("BIG_DATA", ["hive"]),
    "Kafka": ("BIG_DATA", ["kafka"]),
    "Flink": ("BIG_DATA", ["flink"]),
    "Databricks": ("BIG_DATA", ["databricks"]),
    "Snowflake": ("BIG_DATA", ["snowflake"]),
    "BigQuery": ("BIG_DATA", ["bigquery", "big query"]),
    "Redshift": ("BIG_DATA", ["redshift"]),
    "Delta Lake": ("BIG_DATA", ["delta lake"]),
    "Trino": ("BIG_DATA", ["trino", "presto"]),
    "Data Lake": ("BIG_DATA", ["data lake", "datalake", "data lakehouse", "lakehouse"]),
    "Data Warehouse": ("BIG_DATA", ["data warehouse", "datawarehouse", "entrepôt de données", "entrepot de donnees"]),
    # Cloud
    "AWS": ("CLOUD", ["aws", "amazon web services", "s3", "amazon s3"]),
    "Azure": ("CLOUD", ["azure", "microsoft azure"]),
    "GCP": ("CLOUD", ["gcp", "google cloud", "google cloud platform"]),
    "Azure Data Factory": ("CLOUD", ["azure data factory", "adf"]),
    "Microsoft Fabric": ("CLOUD", ["microsoft fabric", "ms fabric"]),
    "Azure Synapse": ("CLOUD", ["azure synapse", "synapse analytics"]),
    # ETL / orchestration
    "Airflow": ("ETL_ORCHESTRATION", ["airflow", "apache airflow"]),
    "dbt": ("ETL_ORCHESTRATION", ["dbt"]),
    "Talend": ("ETL_ORCHESTRATION", ["talend"]),
    "Informatica": ("ETL_ORCHESTRATION", ["informatica"]),
    "NiFi": ("ETL_ORCHESTRATION", ["nifi"]),
    "SSIS": ("ETL_ORCHESTRATION", ["ssis"]),
    "Alteryx": ("ETL_ORCHESTRATION", ["alteryx"]),
    "ETL": ("ETL_ORCHESTRATION", ["etl", "elt"]),
    "Dagster": ("ETL_ORCHESTRATION", ["dagster"]),
    # BI / visualisation
    "Power BI": ("BI_VISUALISATION", ["power bi", "powerbi"]),
    "Tableau": ("BI_VISUALISATION", ["tableau software", "tableau desktop", "tableau server", "tableau prep", "tableau public"]),
    "Qlik": ("BI_VISUALISATION", ["qlik", "qlikview", "qlik sense"]),
    "Looker": ("BI_VISUALISATION", ["looker", "looker studio"]),
    "Metabase": ("BI_VISUALISATION", ["metabase"]),
    "Superset": ("BI_VISUALISATION", ["superset"]),
    "Excel": ("BI_VISUALISATION", ["excel"]),
    "Streamlit": ("BI_VISUALISATION", ["streamlit"]),
    # ML / IA
    "Machine Learning": ("ML_IA", ["machine learning", "apprentissage automatique", "ml"]),
    "Deep Learning": ("ML_IA", ["deep learning", "apprentissage profond"]),
    "NLP": ("ML_IA", ["nlp", "traitement du langage naturel", "traitement automatique du langage"]),
    "LLM": ("ML_IA", ["llm", "llms", "large language model"]),
    "IA Générative": ("ML_IA", ["genai", "gen ai", "ia générative", "ia generative", "intelligence artificielle générative", "ai générative", "generative ai"]),
    "MLOps": ("ML_IA", ["mlops", "ml ops"]),
    "TensorFlow": ("ML_IA", ["tensorflow"]),
    "PyTorch": ("ML_IA", ["pytorch"]),
    "scikit-learn": ("ML_IA", ["scikit-learn", "scikit learn", "sklearn"]),
    "Pandas": ("ML_IA", ["pandas"]),
    "NumPy": ("ML_IA", ["numpy"]),
    "Computer Vision": ("ML_IA", ["computer vision", "vision par ordinateur"]),
    "MLflow": ("ML_IA", ["mlflow"]),
    "Dataiku": ("ML_IA", ["dataiku"]),
    "RAG": ("ML_IA", ["rag", "retrieval augmented generation"]),
    # DevOps / infra
    "Docker": ("DEVOPS", ["docker"]),
    "Kubernetes": ("DEVOPS", ["kubernetes", "k8s"]),
    "Git": ("DEVOPS", ["git", "github", "gitlab", "bitbucket"]),
    "CI/CD": ("DEVOPS", ["ci/cd", "cicd", "ci-cd", "jenkins", "gitlab ci", "github actions"]),
    "Terraform": ("DEVOPS", ["terraform"]),
    "Linux": ("DEVOPS", ["linux", "unix"]),
    "Ansible": ("DEVOPS", ["ansible"]),
    "FastAPI": ("DEVOPS", ["fastapi", "flask", "django"]),
    # Gouvernance / qualité
    "Data Governance": ("GOUVERNANCE_QUALITE", ["data governance", "gouvernance des données", "gouvernance des donnees", "gouvernance de la donnée", "gouvernance de la donnee", "gouvernance data"]),
    "Data Quality": ("GOUVERNANCE_QUALITE", ["data quality", "qualité des données", "qualite des donnees", "qualité de la donnée", "qualite de la donnee", "qualité de données", "qualite de donnees"]),
    "RGPD": ("GOUVERNANCE_QUALITE", ["rgpd", "gdpr"]),
    "Data Catalog": ("GOUVERNANCE_QUALITE", ["data catalog", "data catalogue", "collibra", "alation"]),
    "MDM": ("GOUVERNANCE_QUALITE", ["mdm", "master data management"]),
    "Data Modeling": ("GOUVERNANCE_QUALITE", ["data modeling", "modélisation de données", "modelisation de donnees", "modélisation des données", "modelisation des donnees", "modélisation dimensionnelle", "schéma en étoile", "schema en etoile"]),
    # Méthodes / ERP
    "Agile": ("METHODOLOGIE", ["agile", "scrum", "kanban"]),
    "JIRA": ("METHODOLOGIE", ["jira", "confluence"]),
    "SAP": ("METHODOLOGIE", ["sap", "sap bw", "sap hana"]),
}

_nlp = None
_matcher = None


def _load_matcher():
    global _nlp, _matcher
    if _matcher is None:
        import spacy
        from spacy.matcher import PhraseMatcher

        _nlp = spacy.blank("fr")
        _matcher = PhraseMatcher(_nlp.vocab, attr="LOWER")
        for canonical, (_cat, aliases) in SKILL_CATALOG.items():
            patterns = list(_nlp.tokenizer.pipe(aliases))
            _matcher.add(canonical, patterns)
    return _nlp, _matcher


def extract_skills(title: str | None, description: str | None) -> list[str]:
    text = f"{title or ''}\n{description or ''}".strip()
    if not text:
        return []
    from spacy.util import filter_spans

    nlp, matcher = _load_matcher()
    doc = nlp.make_doc(text)
    spans = filter_spans(list(matcher(doc, as_spans=True)))  # « SQL Server » l'emporte sur « SQL »
    return sorted({s.label_ for s in spans})



_EXP_PATTERNS = [
    # « 3 à 5 ans d'expérience », « 3-5 ans d'expérience » -> borne basse
    re.compile(r"(\d{1,2})\s*(?:a|-|to)\s*\d{1,2}\s*ans?\s*(?:d\s*|de\s*)?(?:experience|exp\b)"),
    # « 5 ans d'expérience », « 5+ ans d'expérience »
    re.compile(r"(\d{1,2})\s*\+?\s*ans?\s*(?:d\s*|de\s*)?(?:experience|exp\b)"),
    # « expérience de 3 ans », « expérience d'au moins 3 ans », « expérience minimum de 3 ans »
    re.compile(r"experience\s*(?:professionnelle\s*)?(?:significative\s*)?(?:de\s*|d\s*)?(?:au moins\s*|minimum\s*(?:de\s*)?|plus de\s*|superieure? a\s*)?(\d{1,2})\s*ans?"),
    # « minimum 3 ans », « au moins 3 ans »
    re.compile(r"(?:minimum|au moins|min\.?)\s*(?:de\s*)?(\d{1,2})\s*ans?"),
    # « 3 ans minimum »
    re.compile(r"(\d{1,2})\s*ans?\s*(?:minimum|min\b|au minimum|ou plus)"),
]
# « forte de 20 ans d'expérience », « depuis 15 ans » : ancienneté de l'entreprise, pas une exigence.
_EXP_COMPANY_CUE = re.compile(r"(?:forte?s?\s+de|fort\s+de|depuis|plus de \d+\s+ans\s+d existence|notre|nos|le groupe)\s*$")
_BEGINNER = re.compile(r"\b(debutant|debutante|jeune diplome|sortie? d ecole|premiere experience)\b")


def _ft_experience(declared: str | None) -> int | None:
    if not isinstance(declared, str) or not declared:
        return None
    t = unaccent(declared).lower()
    if "debutant" in t:
        return 0
    m = re.match(r"\s*(\d+)\s*an", t)
    if m:
        return int(m.group(1))
    m = re.match(r"\s*(\d+)\s*mois", t)
    if m:
        return max(1, round(int(m.group(1)) / 12))
    return None  # « Expérience exigée » sans durée


def extract_experience_years(description: str | None, declared: str | None = None) -> int | None:
    ft = _ft_experience(declared)
    if ft is not None:
        return ft
    text = re.sub(r"\s+", " ", unaccent(description or "").lower().replace("'", " ").replace("’", " "))
    for rx in _EXP_PATTERNS:
        for m in rx.finditer(text):
            years = int(m.group(1))
            if years > 20 or _EXP_COMPANY_CUE.search(text[max(0, m.start() - 20):m.start()]):
                continue
            return years
    if _BEGINNER.search(text):
        return 0
    return None


def experience_level(years: int | None, title: str | None, contract_type: str | None) -> str:
    if contract_type in ("STAGE", "ALTERNANCE"):
        return "JUNIOR"
    if years is not None:
        return "JUNIOR" if years <= 2 else "CONFIRME" if years <= 5 else "SENIOR"
    t = norm_text(title or "")
    if re.search(r"\b(junior|debutant|jr)\b", t):
        return "JUNIOR"
    if re.search(r"\b(senior|sr|lead|principal|expert|staff)\b", t):
        return "SENIOR"
    if re.search(r"\bconfirme\b", t):
        return "CONFIRME"
    return "INCONNU"



_EDU_RULES = [
    ("BAC+2", re.compile(r"\bbac\s*(?:\+|plus)?\s*2\b|\bbts\b|\bdut\b|\bniveau\s*(?:bac\s*\+\s*)?2\b")),
    ("BAC+3", re.compile(r"\bbac\s*(?:\+|plus)?\s*3\b|\blicence\b|\bbachelor\b|\bbut\s+(?:informatique|stid|mmi)\b")),
    ("BAC+4", re.compile(r"\bbac\s*(?:\+|plus)?\s*4\b|\bm1\b")),
    ("BAC+5", re.compile(
        r"\bbac\s*(?:\+|plus)?\s*5\b|\bm2\b|\bmsc\b|\bgrande ecole\b|\bmaster\s*(?:2|ii)\b"
        r"|\b(?:diplome|titulaire|formation|cursus|ecole)\s*(?:d|de|du|en)?\s*(?:un\s*)?(?:master|ingenieur)\b"
        r"|\bingenieur de formation\b|\becole d ingenieurs?\b|\bmaster\s+(?:en|of)\b"
        r"|\bmaster\b(?!\s*(?:data|class|chef|d))(?<!scrum master)")),
    ("DOCTORAT", re.compile(r"\bdoctorat\b|\bphd\b|\bbac\s*\+\s*8\b")),
]
_EDU_ORDER = {"BAC+2": 2, "BAC+3": 3, "BAC+4": 4, "BAC+5": 5, "DOCTORAT": 8}


def extract_education_level(description: str | None) -> str:
    text = unaccent(description or "").lower().replace("'", " ").replace("’", " ")
    found = [lvl for lvl, rx in _EDU_RULES if rx.search(text)]
    if not found:
        return "INCONNU"
    return min(found, key=_EDU_ORDER.get)


_OUT_OF_SCOPE = re.compile(r"data ?cent(?:er|re)|data entry|saisie|courants? faibles?|frigoriste|electricite|electricien")
_OUT_OF_SCOPE_CONTEXT = re.compile(r"data collection|genie civil|btp|chantier")
_DATA_ROLE = re.compile(
    r"data analy|data engineer|data scien|\banalyste\b|architect|ingenieur (?:data|donnees)"
    r"|chefs?(?: fe| e)? de projets? data|product owner data|data product"
)


_FAMILY_RULES = [
    ("DATA_SCIENTIST", r"data scien|scientifique des donnees|data science|statisticien"),
    ("ML_IA", r"machine learning|\bml\b|mlops|\bai engineer|\bia engineer|ingenieur (?:ia|ai)\b|deep learning|\bnlp\b|computer vision|\bllm|genai|ia generative|ingenieur intelligence artificielle|prompt engineer"),
    ("DATA_ARCHITECT", r"architect|data model(?:er|eur|euse|ler)"),
    ("DATA_ENGINEER", r"data engineer|data infrastructure|infrastructure data|ingenieur (?:data|donnees|big data|etl)|ingenieur de donnees|integrateur de donnees|integratrice de donnees|dataops|data ops|\betl\b|big data|developpe(?:ur|use)?(?: se)? (?:data|big data|etl|spark|talend|python data)|data developer|analytics engineer|tech lead data|data platform|ingenieur logiciel data|cloud data|data ingenieur|engineer.*\bdata\b|\bdata\b.*engineer|lead (?:technique )?data|data integration|data integrateur|talend|admin(?:istrateur)? (?:data|base)|\bdba\b|integrateur data|ingenieur.*\bdata\b"),
    ("DATA_ANALYST", r"data analy|analyste (?:de )?donnee|analyste data|analyste bi|\banalyste\b|business analyst|analytics|data insight|analyste de donnees|chargee? d etudes? (?:data|statistique)"),
    ("BI", r"\bbi\b|business intelligence|decisionnel|power ?bi|qlik|reporting|dataviz|data visuali"),
    ("DATA_GOVERNANCE", r"gouvernance|data steward|data owner|data quality|qualite (?:des |de la )?donnee|\bdpo\b|data protection|master data|\bmdm\b|data manager|data office|data catalog|conformite|data management|data privacy|data governance|data controleur|gestionnaire (?:de )?(?:donnees|data)|data controller"),
    ("DATA_ANALYST", r"\banalyst\b"),  # après la gouvernance : « Data Quality Analyst » reste en gouvernance
    ("MANAGEMENT", r"chefs?(?: fe| e)? de projets?|chefs?(?: fe| e)? de mission|solution owner|project manager|product owner|product manager|\bpmo\b|scrum master|responsable|manager|directeur|directrice|head of|\bcto\b|\bcdo\b|delivery|\bpo\b"),
    ("CONSULTANT_DATA", r"consultant|consultante|expert|referent data|data expert"),
]
_FAMILY_RULES = [(name, re.compile(rx)) for name, rx in _FAMILY_RULES]


_GENERIC_ANALYST = re.compile(r"business analy|\banalyste?s?\b")
_DATA_TERMS = re.compile(
    r"\bdata\b|donnee|\bbi\b|decisionnel|analytics|\bia\b|\bai\b|intelligence artificielle|machine learning|\bml\b"
    r"|big ?data|\betl\b|dataviz|power ?bi|scientist|statisti|\bsql\b|mlops|\bllm|database|talend|informatica|\bdba\b"
    r"|sgbd|postgres|mongodb|\bnlp\b|gen ?ai|computer vision|deep learning|business intelligence|\bqlik|\btableau\b"
    r"|master data|\brgpd\b|\bgdpr\b|dataiku|snowflake|databricks|spark|hadoop|kafka|reporting|\bkpi"
)


def classify_job_family(title: str | None) -> str:
    t = norm_text(title or "")
    if not t:
        return "AUTRE"
    # norm_text enlève les caractères spéciaux ; on garde les mots pour les règles ci-dessus.
    if _OUT_OF_SCOPE.search(t):
        return "HORS_PERIMETRE"
    if _OUT_OF_SCOPE_CONTEXT.search(t) and not _DATA_ROLE.search(t):
        return "HORS_PERIMETRE"
    generic_analyst = bool(_GENERIC_ANALYST.search(t)) and not _DATA_TERMS.search(t)
    for name, rx in _FAMILY_RULES:
        if name == "DATA_ANALYST" and generic_analyst:
            continue  # analyste sans terme data : on laisse les règles suivantes décider
        if rx.search(t):
            return name
    
    if not _DIGITAL_DOMAIN.search(t):
        return "HORS_PERIMETRE"
    return "AUTRE"


_DIGITAL_DOMAIN = re.compile(
    r"\bdata\b|donnee|\bbi\b|\bia\b|\bai\b|\bml\b|analy|statisti|actuai|quant"
    r"|\bsql\b|python|java|scala|spark|\bsas\b|\br\b|cloud|devops|\bsre\b|kubernetes|docker"
    r"|developpeu|developer|developpement (?:logiciel|informatique|web|applicati)|logiciel|software"
    r"|informati|\bit\b|\bsi\b|systemes? d information|numerique|digital|\btech\b|technolog"
    r"|ingenieur|engineer|architect|cyber|securite (?:informatique|des si)|reseau|infrastructure"
    r"|\berp\b|\bsap\b|\bcrm\b|salesforce|servicenow|web|\bapi\b|product|projet|\bpmo\b"
    r"|consultant|reporting|etl|algorithm|intelligence|automatisation|automation|\brpa\b|machine|modelisa"
    r"|sgbd|\boracle\b|base de donnees|\bdba\b|martech"
)


DATA_SCORE_THRESHOLD = 3
DATA_SCORE_MAX_EVIDENCE = 5

_SCORE_TITLE_DATA = re.compile(
    r"\bdata|donnee|\bbi\b|decisionnel|analytics|\bia\b|\bai\b|intelligence artificielle|artificial intelligence"
    r"|machine learning|\bml\b|big ?data|datascien|\betl\b|dataviz|power ?bi|statisti|\bsql\b|mlops|\bllm"
    r"|database|talend|informatica|\bdba\b|sgbd|postgres|mongodb|\bnlp\b|gen ?ai|computer vision|deep learning"
    r"|business intelligence|\bqlik|\btableau\b|master data|\bmdg\b|\brgpd\b|\bgdpr\b|\bdpo\b|dataiku"
    r"|snowflake|databricks|spark|hadoop|kafka|collibra|semarchy|\bebx\b"
)
_SCORE_SALES = re.compile(
    r"commercial|business develop|account (?:manager|executive)|\bsales\b|avant vente|key account"
    r"|ingenieur d affaires|charge d affaires"
)

_SCORE_DATA_SKILLS = {
    "DAX", "SAS", "R",
    "Spark", "Hadoop", "Hive", "Kafka", "Flink", "Databricks", "Snowflake", "BigQuery", "Redshift",
    "Delta Lake", "Trino", "Data Lake", "Data Warehouse",
    "Azure Data Factory", "Microsoft Fabric", "Azure Synapse",
    "Airflow", "dbt", "Talend", "Informatica", "NiFi", "SSIS", "Alteryx", "ETL", "Dagster",
    "Power BI", "Tableau", "Qlik", "Looker", "Metabase", "Superset",
    "Machine Learning", "Deep Learning", "NLP", "LLM", "IA Générative", "MLOps", "TensorFlow", "PyTorch",
    "scikit-learn", "Pandas", "NumPy", "Computer Vision", "MLflow", "Dataiku", "RAG",
    "Data Governance", "Data Quality", "RGPD", "Data Catalog", "MDM", "Data Modeling",
}

_SCORE_DB_SKILLS = {"SQL", "PostgreSQL", "MySQL", "SQL Server", "Oracle", "MongoDB", "NoSQL", "Cassandra", "Neo4j", "ClickHouse"}
_SCORE_DB_TEXT = re.compile(r"bases? de donnees|\bsgbd\b|requetes? sql")

_SCORE_MISSIONS = [(name, re.compile(rx)) for name, rx in [
    ("pipelines de données", r"pipelines? (?:de )?(?:donnees|data)|data pipelines?|flux de donnees"),
    ("modélisation de données", r"modelisation (?:des |de )?donnees|modele de donnees|data model"),
    ("tableaux de bord", r"tableaux? de bord|dashboards?|dataviz|data visuali"),
    ("entrepôt / lac de données", r"entrepots? de donnees|datawarehouse|data warehouse|datamart|data lake|lakehouse"),
    ("analyse de données", r"analyses? (?:des |de )?donnees|analyse statistique|data analy"),
    ("qualité / gouvernance des données", r"qualite des donnees|gouvernance des donnees|data quality|data governance|referentiels? de donnees"),
    ("modèles ML / IA", r"modeles? (?:de )?(?:machine learning|ml|predictifs?|statistiques?)|apprentissage automatique|intelligence artificielle|\bia generative\b|\bllm"),
]]


def data_relevance(title: str | None, description: str | None, skills: list[str] | None) -> tuple[int, str]:
    """Score de pertinence data d'une offre et son explication lisible (data_reason)."""
    t = norm_text(title or "")
    d = norm_text((description or "")[:4000])
    reasons: list[str] = []

    # 1. Titre
    if _OUT_OF_SCOPE.search(t) or (_OUT_OF_SCOPE_CONTEXT.search(t) and not _DATA_ROLE.search(t)):
        title_pts = -5
        reasons.append("titre exclu (data center, saisie, courants faibles, électricité, BTP...) -5")
    elif _SCORE_TITLE_DATA.search(t):
        title_pts = 3
        reasons.append("titre data +3")
        if _SCORE_SALES.search(t) and not _DATA_ROLE.search(t):
            title_pts -= 3
            reasons.append("métier commercial -3")
    elif not _DIGITAL_DOMAIN.search(t):
        title_pts = -3
        reasons.append("titre hors numérique -3")
    else:
        title_pts = 0
        reasons.append("titre IT sans terme data 0")

    
    techs = sorted({s for s in (skills or []) if s in _SCORE_DATA_SKILLS})
    dbs = sorted({s for s in (skills or []) if s in _SCORE_DB_SKILLS})
    if dbs or _SCORE_DB_TEXT.search(d):
        techs.append("bases de données" + (f" ({', '.join(dbs[:3])})" if dbs else ""))
    missions = [name for name, rx in _SCORE_MISSIONS if rx.search(d)]
    evidence = min(len(techs) + len(missions), DATA_SCORE_MAX_EVIDENCE)
    if techs:
        reasons.append("technos data : " + ", ".join(techs[:6]))
    if missions:
        reasons.append("missions data : " + ", ".join(missions[:4]))
    reasons.append(f"preuves +{evidence}")

    return title_pts + evidence, " ; ".join(reasons)