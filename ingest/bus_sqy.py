import argparse
import os
import uuid
from dotenv import load_dotenv
from ingest.db import get_connection
from ingest.http import get_with_retry
from ingest.store import store_items, store_rejects
from ingest.validate import validate_bus_line

load_dotenv()

SOURCE_NAME = "bus_sqy"
TABLE_NAME = "bus_sqy_raw"

FAKE_BAD_ITEMS = [
    {"id": 900001, "ligne": "", "reseau": "SAINT-QUENTIN-EN-YVELINES", "pmr": True, "shape_len": 1200.0},
    {"id": 900002, "ligne": "BAD_PMR", "reseau": "SAINT-QUENTIN-EN-YVELINES", "pmr": "oui", "shape_len": 1200.0},
    {"id": 900003, "ligne": "BAD_LEN", "reseau": "SAINT-QUENTIN-EN-YVELINES", "pmr": False, "shape_len": -50.0},
    {"id": 900004, "ligne": "BAD_NET", "reseau": "RESEAU_INCONNU", "pmr": True, "shape_len": 800.0},
]


def run(inject_fake: bool = False) -> None:
    current_url: str | None = os.environ["BUS_SQY_API_URL"]
    run_id = str(uuid.uuid4())
    total_ins, total_dup, total_rej = 0, 0, 0

    with get_connection() as conn:
        while current_url:
            resp = get_with_retry(current_url)
            data = resp.json()
            items = data.get("results", [])

            if inject_fake:
                items = items + FAKE_BAD_ITEMS
                inject_fake = False  # injecter les 4 fausses lignes une seule fois

            valides: list[dict] = []
            rejets: list[tuple[dict, str]] = []
            for item in items:
                ok, raison = validate_bus_line(item)
                if ok:
                    valides.append(item)
                else:
                    rejets.append((item, raison or "Raison inconnue"))

            ins, dup = store_items(conn, TABLE_NAME, SOURCE_NAME, current_url, valides, run_id, id_field="id")
            rej = store_rejects(conn, SOURCE_NAME, current_url, rejets, run_id, id_field="id")

            total_ins += ins
            total_dup += dup
            total_rej += rej

            if rejets:
                print(f"[rejets] exemple : {rejets[0][1]}")

            current_url = data.get("next")

    print(f"run {run_id} : {total_ins} insérées, {total_dup} doublons, {total_rej} rejetées")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-rejets", action="store_true", help="Injecte 4 fausses lignes pour tester les rejets")
    args = parser.parse_args()
    run(inject_fake=args.test_rejets)