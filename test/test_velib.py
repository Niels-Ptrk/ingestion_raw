import os
import unittest
import oracledb
from dotenv import load_dotenv
from ingest.velib import store

load_dotenv()

TEST_SOURCE = "test_velib_unitaire"


class TestVelibIdempotence(unittest.TestCase):
    def _cleanup(self) -> None:
        with oracledb.connect(
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            dsn=os.environ["DB_DSN"],
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM velib_raw WHERE source = :1", [TEST_SOURCE])
            conn.commit()

    def setUp(self) -> None:
        self._cleanup()

    def tearDown(self) -> None:
        self._cleanup()

    def test_store_twice_keeps_single_row(self) -> None:
        sample = {"station_id": 999999999, "num_bikes_available": 5}

        ins1, dup1 = store([sample], "test-run-1", source=TEST_SOURCE)
        ins2, dup2 = store([sample], "test-run-2", source=TEST_SOURCE)

        self.assertEqual((ins1, dup1), (1, 0))
        self.assertEqual((ins2, dup2), (0, 1))

        with oracledb.connect(
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            dsn=os.environ["DB_DSN"],
        ) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM velib_raw WHERE source = :1",
                    [TEST_SOURCE],
                )
                count = cur.fetchone()[0]

        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()