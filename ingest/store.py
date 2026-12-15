import hashlib
import json
import oracledb


def store_items(
    conn: oracledb.Connection,
    table_name: str,
    source: str,
    endpoint: str,
    items: list[dict],
    run_id: str,
    id_field: str = "id",
) -> tuple[int, int]:
    """Insère une liste d'objets JSON dans table_name en ignorant ORA-00001."""
    sql = f"""
        INSERT INTO {table_name} (source, endpoint, external_id, run_id, payload, payload_hash)
        VALUES (:1, :2, :3, :4, :5, :6)
    """

    inserees = 0
    doublons = 0

    with conn.cursor() as cur:
        # Nécessaire pour éviter ORA-01461 si une issue GitHub dépasse 4 000 octets
        cur.setinputsizes(None, None, None, None, oracledb.DB_TYPE_JSON, None)

        for item in items:
            external_id = str(item[id_field])
            raw = json.dumps(item, sort_keys=True, default=str)
            payload_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

            try:
                cur.execute(sql, [source, endpoint, external_id, run_id, item, payload_hash])
                inserees += 1
            except oracledb.IntegrityError as err:
                error_obj, = err.args
                if error_obj.code == 1:  # ORA-00001 : doublon
                    doublons += 1
                else:
                    raise

    conn.commit()
    return inserees, doublons

def store_rejects(
    conn: oracledb.Connection,
    source: str,
    endpoint: str,
    rejects: list[tuple[dict, str]],
    run_id: str,
    id_field: str = "id",
) -> int:
    """Enregistre les lignes rejetées avec leur raison dans staging.rejets."""
    if not rejects:
        return 0

    sql = """
        INSERT INTO rejets (source, endpoint, external_id, raison, run_id, payload)
        VALUES (:1, :2, :3, :4, :5, :6)
    """
    with conn.cursor() as cur:
        cur.setinputsizes(None, None, None, None, None, oracledb.DB_TYPE_JSON)
        for item, raison in rejects:
            raw_id = item.get(id_field)
            external_id = str(raw_id) if raw_id is not None else None
            cur.execute(sql, [source, endpoint, external_id, raison, run_id, item])

    conn.commit()
    return len(rejects)