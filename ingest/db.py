import os
import oracledb
from dotenv import load_dotenv

load_dotenv()

def get_connection() -> oracledb.Connection:
    """Ouvre une connexion Oracle depuis les variables d'environnement."""
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=os.environ["DB_DSN"],
    )


def get_checkpoint(conn: oracledb.Connection, source: str) -> str | None:
    """Lit la dernière position enregistrée pour une source donnée."""
    sql = "SELECT cursor_value FROM checkpoints WHERE source = :1"
    with conn.cursor() as cur:
        cur.execute(sql, [source])
        row = cur.fetchone()
        return row[0] if row else None


def set_checkpoint(
    conn: oracledb.Connection,
    source: str,
    cursor_value: str | None,
) -> None:
    """Insère ou met à jour le checkpoint d'une source (UPSERT) puis commite."""
    sql = """
        MERGE INTO checkpoints c
        USING (
            SELECT :1 AS source,
                   CAST(:2 AS VARCHAR2(1000)) AS cursor_value
            FROM dual
        ) src
        ON (c.source = src.source)
        WHEN MATCHED THEN
            UPDATE SET c.cursor_value = src.cursor_value,
                       c.updated_at = SYSTIMESTAMP
        WHEN NOT MATCHED THEN
            INSERT (source, cursor_value, updated_at)
            VALUES (src.source, src.cursor_value, SYSTIMESTAMP)
    """
    with conn.cursor() as cur:
        cur.execute(sql, [source, cursor_value])
    conn.commit()