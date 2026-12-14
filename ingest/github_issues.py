import os
import uuid
from dotenv import load_dotenv
from ingest.db import get_checkpoint, get_connection, set_checkpoint
from ingest.http import get_with_retry
from ingest.store import store_items

load_dotenv()

SOURCE_NAME = "github_issues"
TABLE_NAME = "github_issues_raw"


def run() -> tuple[int, int]:
    start_url = os.environ["GITHUB_API_URL"]
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    run_id = str(uuid.uuid4())
    total_inserees = 0
    total_doublons = 0
    page_num = 0

    with get_connection() as conn:
        saved_cursor = get_checkpoint(conn, SOURCE_NAME)
        current_url: str | None = saved_cursor or start_url

        if saved_cursor:
            print(f"[reprise] checkpoint trouvé, reprise depuis : {current_url}")
        else:
            print(f"[démarrage] aucun checkpoint, départ depuis : {current_url}")

        while current_url is not None:
            page_num += 1
            response = get_with_retry(current_url, headers=headers)
            items = response.json()
            quota = response.headers.get("X-RateLimit-Remaining", "n/a")

            # 1. Insérer et commiter la page d'abord
            ins, dup = store_items(
                conn=conn,
                table_name=TABLE_NAME,
                source=SOURCE_NAME,
                endpoint=current_url,
                items=items,
                run_id=run_id,
                id_field="id",
            )
            total_inserees += ins
            total_doublons += dup

            print(
                f"[page {page_num}] url={current_url} | objets={len(items)} "
                f"| insérées={ins} | doublons={dup} | quota_restant={quota}"
            )

            # 2. Lire l'URL suivante fournie par l'API, puis écrire le checkpoint
            next_url = response.links.get("next", {}).get("url")
            set_checkpoint(conn, SOURCE_NAME, next_url)
            current_url = next_url

    print(f"[fin] run {run_id} : total {total_inserees} insérées, {total_doublons} doublons")
    return total_inserees, total_doublons


if __name__ == "__main__":
    run()