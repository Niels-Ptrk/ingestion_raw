from datetime import datetime, timedelta
import sys

from airflow import DAG
from airflow.operators.python import PythonOperator

# Permet d'importer ton module `ingest` monté dans le conteneur
if "/opt/airflow/ingestion_raw" not in sys.path:
    sys.path.insert(0, "/opt/airflow/ingestion_raw")

from ingest.db import get_connection
from ingest import bus_sqy, to_integration, to_mart


def check_oracle():
    with get_connection() as conn:
        print("Oracle OK :", conn.version)


def task_extraire_et_valider():
    bus_sqy.run(inject_fake=False)


def task_integration():
    ins, maj, inch = to_integration.run()
    print(f"Integration : {ins} insérées, {maj} mises à jour, {inch} inchangées")


def task_mart():
    ins, maj, sup, inch = to_mart.run()
    print(f"Mart : {ins} insérées, {maj} mises à jour, {sup} supprimées, {inch} inchangées")


default_args = {
    "owner": "m1-data",
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="ingestion_bus_sqy",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
    default_args=default_args,
    tags=["sqy", "bus", "tp4"],
) as dag:
    t_oracle = PythonOperator(
        task_id="oracle_disponible",
        python_callable=check_oracle,
    )

    t_staging = PythonOperator(
        task_id="charger_staging",
        python_callable=task_extraire_et_valider,
    )

    t_integration = PythonOperator(
        task_id="transformer_integration",
        python_callable=task_integration,
    )

    t_mart = PythonOperator(
        task_id="construire_mart",
        python_callable=task_mart,
    )

    t_oracle >> t_staging >> t_integration >> t_mart