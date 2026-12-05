#!/bin/bash
# Charge le socle dans BigQuery pour Looker Studio (les chargements sont gratuits ; ~2 Mo de stockage).
# Schémas explicites : l'autodétection lirait le code département « 02 » comme l'entier 2.
set -euo pipefail
P=${GCP_PROJECT:-portfolio-data-vr}; D=urgences_hdf
cd "$(dirname "$0")/../data"
bq --project_id=$P --location=EU mk -f --dataset --description "Projet 30 : un tableau de bord, trois outils" $P:$D

charger() { bq --project_id=$P --location=EU load --replace --source_format=CSV --skip_leading_rows=1 "$D.$1" "$1.csv" "$2"; }
charger fait_passages_jour date:DATE,dep:STRING,nb_passages:FLOAT,annee:INTEGER,mois:INTEGER,jour_semaine:STRING,num_jour_semaine:INTEGER,semaine:DATE,jour_pic:BOOLEAN
charger fait_passages_france_jour date:DATE,nb_passages:FLOAT,annee:INTEGER,population:INTEGER
charger dim_departement dep:STRING,libelle_dep:STRING
charger dim_population dep:STRING,annee:INTEGER,population:INTEGER
charger fait_epidemies_semaine semaine:DATE,dep:STRING,pathologie:STRING,taux_passages:FLOAT
charger dim_etablissement_sae finess:STRING,etablissement:STRING,dep:STRING,type:STRING,PASSU:INTEGER,dt80:FLOAT,dt18:FLOAT,dtMCO:FLOAT,dtLS:FLOAT,dtHAD:FLOAT,dtEXT:FLOAT,LIT_UHCD:FLOAT,SEJ_UHCD:FLOAT,part_80:FLOAT,taux_hospit:FLOAT

# Grain année × département : le taux de recours s'y calcule sans piège (voir DICTIONNAIRE.md, M3)
bq --project_id=$P --location=EU query --use_legacy_sql=false --replace --destination_table=$D.annuel_dep \
"SELECT p.dep, d.libelle_dep, p.annee, SUM(p.nb_passages) AS passages, pop.population,
        10000 * SUM(p.nb_passages) / pop.population AS taux_recours
 FROM $D.fait_passages_jour p
 JOIN $D.dim_departement d USING (dep)
 JOIN $D.dim_population pop USING (dep, annee)
 GROUP BY p.dep, d.libelle_dep, p.annee, pop.population" >/dev/null
echo "Recette R03 :"
bq --project_id=$P --location=EU query --use_legacy_sql=false --format=csv \
  "SELECT ROUND(10000 * SUM(passages) / SUM(population), 2) AS taux_region_2023 FROM $D.annuel_dep WHERE annee = 2023"
