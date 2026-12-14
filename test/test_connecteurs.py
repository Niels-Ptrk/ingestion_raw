import oracledb
import pytest
import requests
import responses

from ingest import github_issues
from ingest.http import get_with_retry
from ingest.store import store_items


class _FakeOraError:
    """Simule l'objet erreur interne d'oracledb pour ORA-00001."""

    def __init__(self, code: int) -> None:
        self.code = code


class FakeCursor:
    """Faux curseur Oracle en mémoire qui simule la contrainte UNIQUE."""

    def __init__(self, unique_keys: set[tuple[str, str, str]]) -> None:
        self.unique_keys = unique_keys

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None

    def setinputsizes(self, *args) -> None:
        pass

    def execute(self, sql: str, params: list) -> None:
        # params = [source, endpoint, external_id, run_id, item, payload_hash]
        key = (params[0], params[2], params[5])
        if key in self.unique_keys:
            raise oracledb.IntegrityError(_FakeOraError(1))
        self.unique_keys.add(key)


class FakeConnection:
    """Fausse connexion Oracle en mémoire pour tester sans base."""

    def __init__(self) -> None:
        self.unique_keys: set[tuple[str, str, str]] = set()
        self.commits = 0

    def __enter__(self) -> "FakeConnection":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None

    def cursor(self) -> FakeCursor:
        return FakeCursor(self.unique_keys)

    def commit(self) -> None:
        self.commits += 1


# 1. Pagination sur deux pages + sauvegarde/reset du checkpoint
def test_pagination_two_pages(monkeypatch) -> None:
    page1_url = "https://api.example.com/issues?page=1"
    page2_url = "https://api.example.com/issues?page=2"

    monkeypatch.setenv("GITHUB_API_URL", page1_url)
    monkeypatch.setenv("GITHUB_TOKEN", "fake-token")

    fake_conn = FakeConnection()
    checkpoint_history: list[str | None] = []

    monkeypatch.setattr(github_issues, "get_connection", lambda: fake_conn)
    monkeypatch.setattr(github_issues, "get_checkpoint", lambda conn, src: None)
    monkeypatch.setattr(
        github_issues,
        "set_checkpoint",
        lambda conn, src, val: checkpoint_history.append(val),
    )

    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.GET,
            page1_url,
            json=[{"id": 1, "title": "Issue 1"}, {"id": 2, "title": "Issue 2"}],
            headers={"Link": f'<{page2_url}>; rel="next"', "X-RateLimit-Remaining": "4999"},
            status=200,
        )
        rsps.add(
            responses.GET,
            page2_url,
            json=[{"id": 3, "title": "Issue 3"}],
            headers={"X-RateLimit-Remaining": "4998"},
            status=200,
        )

        inserees, doublons = github_issues.run()

        assert len(rsps.calls) == 2

    assert (inserees, doublons) == (3, 0)
    assert checkpoint_history == [page2_url, None]
    assert fake_conn.commits == 2


# 2. Erreur 429 avec Retry-After puis succès
def test_retry_429_then_success(monkeypatch) -> None:
    sleep_calls: list[float] = []
    monkeypatch.setattr("ingest.http.time.sleep", sleep_calls.append)

    url = "https://api.example.com/issues"
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.GET,
            url,
            json={"message": "rate limit"},
            headers={"Retry-After": "2"},
            status=429,
        )
        rsps.add(responses.GET, url, json=[{"id": 10}], status=200)

        resp = get_with_retry(url, max_attempts=5)

        assert len(rsps.calls) == 2

    assert resp.status_code == 200
    assert sleep_calls == [2.0]


# 3. Erreur 401 jamais réessayée (arrêt immédiat avec message de l'API)
def test_401_never_retried(monkeypatch) -> None:
    sleep_calls: list[float] = []
    monkeypatch.setattr("ingest.http.time.sleep", sleep_calls.append)

    url = "https://api.example.com/issues"
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.GET,
            url,
            json={"message": "Bad credentials"},
            status=401,
        )

        with pytest.raises(requests.HTTPError) as exc_info:
            get_with_retry(url, max_attempts=5)

        assert len(rsps.calls) == 1

    assert "Bad credentials" in str(exc_info.value)
    assert sleep_calls == []


# 4. Abandon après le maximum de tentatives (5 essais sur erreur 503)
def test_abandon_after_max_attempts(monkeypatch) -> None:
    sleep_calls: list[float] = []
    monkeypatch.setattr("ingest.http.time.sleep", sleep_calls.append)

    url = "https://api.example.com/issues"
    with responses.RequestsMock() as rsps:
        for _ in range(5):
            rsps.add(responses.GET, url, json={"message": "Service unavailable"}, status=503)

        with pytest.raises(requests.RequestException):
            get_with_retry(url, max_attempts=5)

        assert len(rsps.calls) == 5

    # 5 tentatives = 4 pauses entre les essais
    assert len(sleep_calls) == 4


# 5. Comptage des doublons dans store_items via faux curseur
def test_store_counts_duplicates() -> None:
    fake_conn = FakeConnection()
    items = [
        {"id": 42, "title": "Issue 42"},
        {"id": 42, "title": "Issue 42"},  # doublon exact
        {"id": 43, "title": "Issue 43"},
    ]

    ins1, dup1 = store_items(
        conn=fake_conn,
        table_name="github_issues_raw",
        source="github_issues",
        endpoint="https://api.example.com/issues",
        items=items,
        run_id="run-test-1",
    )

    assert (ins1, dup1) == (2, 1)
    assert len(fake_conn.unique_keys) == 2
    assert fake_conn.commits == 1