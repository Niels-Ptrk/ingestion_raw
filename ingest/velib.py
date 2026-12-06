import hashlib
import json
import os
import uuid
import oracledb
import requests
from dotenv import load_dotenv

load_dotenv()

SOURCE_NAME = "velib_metropole"
API_URL = "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_status.json"


def fetch() -> list[dict]:
    """Appelle l'API Vélib' Métropole et renvoie la liste brute des stations."""
    response = requests.get(API_URL, timeout=10)
    response.raise_for_status()
    data = response.json()
    return data["data"]["stations"]


def store(items: list[dict], run_id: str, source: str = SOURCE_NAME) -> tuple[int, int]:
    """Insère chaque station dans staging.velib_raw en ignorant les doublons ORA-00001."""
    db_user = os.environ["DB_USER"]
    db_password = os.environ["DB_PASSWORD"]
    db_dsn = os.environ["DB_DSN"]

    sql = """
        INSERT INTO velib_raw (source, endpoint, external_id, run_id, payload, payload_hash)
        VALUES (:1, :2, :3, :4, :5, :6)
    """

    inserees = 0
    doublons = 0

    with oracledb.connect(user=db_user, password=db_password, dsn=db_dsn) as conn:
        with conn.cursor() as cur:
            for item in items:
                external_id = str(item["station_id"])
                raw = json.dumps(item, sort_keys=True)
                payload_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

                try:
                    cur.execute(
                        sql,
                        [source, API_URL, external_id, run_id, raw, payload_hash],
                    )
                    inserees += 1
                except oracledb.IntegrityError as err:
                    error_obj, = err.args
                    if error_obj.code == 1:  # ORA-00001 : contrainte UNIQUE violée
                        doublons += 1
                    else:
                        raise

        conn.commit()

    return inserees, doublons


if __name__ == "__main__":
    run_id = str(uuid.uuid4())
    items = fetch()
    inserees, doublons = store(items, run_id)
    print(f"run {run_id} : {inserees} insérées, {doublons} doublons")