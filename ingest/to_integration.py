import os
import oracledb
from dotenv import load_dotenv

load_dotenv()


def run() -> tuple[int, int, int]:
    sql_read_staging = """
        WITH latest AS (
            SELECT json_value(payload, '$.id' RETURNING NUMBER) AS ligne_id,
                   json_value(payload, '$.ligne') AS nom_ligne,
                   json_value(payload, '$.reseau') AS reseau,
                   json_value(payload, '$.classement_ligne') AS classement_ligne,
                   CASE
                       WHEN json_value(payload, '$.pmr') = 'true' THEN 1
                       ELSE 0
                   END AS pmr,
                   ROUND(json_value(payload, '$.shape_len' RETURNING NUMBER), 2) AS shape_len,
                   ingested_at AS source_ingested_at,
                   ROW_NUMBER() OVER (
                       PARTITION BY external_id
                       ORDER BY ingested_at DESC, id DESC
                   ) AS rn
            FROM staging.bus_sqy_raw
        )
        SELECT ligne_id, nom_ligne, reseau, classement_ligne, pmr, shape_len, source_ingested_at
        FROM latest
        WHERE rn = 1
    """

    sql_read_existing = """
        SELECT ligne_id, nom_ligne, reseau, classement_ligne, pmr, shape_len
        FROM lignes_bus_sqy
    """

    sql_insert = """
        INSERT INTO lignes_bus_sqy
            (ligne_id, nom_ligne, reseau, classement_ligne, pmr, shape_len, source_ingested_at)
        VALUES (:1, :2, :3, :4, :5, :6, :7)
    """

    sql_update = """
        UPDATE lignes_bus_sqy
        SET nom_ligne = :1,
            reseau = :2,
            classement_ligne = :3,
            pmr = :4,
            shape_len = :5,
            source_ingested_at = :6,
            updated_at = SYSTIMESTAMP
        WHERE ligne_id = :7
    """

    inserees, mises_a_jour, inchangees = 0, 0, 0

    with oracledb.connect(
        user=os.environ["INTEGRATION_USER"],
        password=os.environ["INTEGRATION_PASSWORD"],
        dsn=os.environ["DB_DSN"],
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_read_existing)
            existing = {
                int(row[0]): (row[1], row[2], row[3], int(row[4]), round(float(row[5]), 2))
                for row in cur.fetchall()
            }

            cur.execute(sql_read_staging)
            rows = cur.fetchall()

            for ligne_id, nom_ligne, reseau, classement, pmr, shape_len, ingested_at in rows:
                lid = int(ligne_id)
                new_vals = (nom_ligne, reseau, classement, int(pmr), round(float(shape_len), 2))

                if lid not in existing:
                    cur.execute(sql_insert, [lid, *new_vals, ingested_at])
                    inserees += 1
                elif existing[lid] != new_vals:
                    cur.execute(sql_update, [*new_vals, ingested_at, lid])
                    mises_a_jour += 1
                else:
                    inchangees += 1

        conn.commit()

    print(
        f"integration.lignes_bus_sqy : {inserees} insérées, "
        f"{mises_a_jour} mises à jour, {inchangees} inchangées"
    )
    return inserees, mises_a_jour, inchangees


if __name__ == "__main__":
    run()