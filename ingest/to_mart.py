import os
import oracledb
from dotenv import load_dotenv

load_dotenv()


def run() -> tuple[int, int, int, int]:
    sql_read_integration = """
        SELECT COALESCE(NULLIF(TRIM(reseau), ''), 'NON_RENSEIGNE') AS reseau,
               COUNT(*) AS nb_lignes_calculees,
               SUM(pmr) AS nb_pmr,
               ROUND(SUM(shape_len), 2) AS longueur_totale
        FROM integration.lignes_bus_sqy
        GROUP BY COALESCE(NULLIF(TRIM(reseau), ''), 'NON_RENSEIGNE')
    """

    sql_read_existing = """
        SELECT reseau, nb_lignes_calculees, nb_pmr, longueur_totale
        FROM mart_bus_par_reseau
    """

    sql_insert = """
        INSERT INTO mart_bus_par_reseau
            (reseau, nb_lignes_calculees, nb_pmr, longueur_totale)
        VALUES (:1, :2, :3, :4)
    """

    sql_update = """
        UPDATE mart_bus_par_reseau
        SET nb_lignes_calculees = :1,
            nb_pmr = :2,
            longueur_totale = :3,
            updated_at = SYSTIMESTAMP
        WHERE reseau = :4
    """

    sql_delete = """
        DELETE FROM mart_bus_par_reseau
        WHERE reseau = :1
    """

    inserees, mises_a_jour, supprimees, inchangees = 0, 0, 0, 0

    with oracledb.connect(
        user=os.environ["MART_USER"],
        password=os.environ["MART_PASSWORD"],
        dsn=os.environ["DB_DSN"],
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_read_existing)
            existing = {
                row[0]: (int(row[1]), int(row[2]), round(float(row[3]), 2))
                for row in cur.fetchall()
            }

            cur.execute(sql_read_integration)
            computed = {
                row[0]: (int(row[1]), int(row[2]), round(float(row[3]), 2))
                for row in cur.fetchall()
            }

            for reseau, new_vals in computed.items():
                if reseau not in existing:
                    cur.execute(sql_insert, [reseau, *new_vals])
                    inserees += 1
                elif existing[reseau] != new_vals:
                    cur.execute(sql_update, [*new_vals, reseau])
                    mises_a_jour += 1
                else:
                    inchangees += 1

            for reseau in existing:
                if reseau not in computed:
                    cur.execute(sql_delete, [reseau])
                    supprimees += 1

        conn.commit()

    print(
        f"mart.mart_bus_par_reseau : {inserees} insérées, "
        f"{mises_a_jour} mises à jour, {supprimees} supprimées, {inchangees} inchangées"
    )
    return inserees, mises_a_jour, supprimees, inchangees


if __name__ == "__main__":
    run()