#!/bin/bash

# Crée seulement les schémas de l'entrepôt :
#  gold         : schéma en étoile lu par Power BI ;
#  gold_staging : tables de transit utilisées pendant un chargement.

set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DWH_DB" <<-EOSQL
    CREATE SCHEMA IF NOT EXISTS gold;
    CREATE SCHEMA IF NOT EXISTS gold_staging;
EOSQL

echo "Schémas 'gold' et 'gold_staging' prêts dans '${POSTGRES_DWH_DB}'."