import requests


def fetch_page(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 10,
) -> requests.Response:
    """Effectue un GET HTTP et renvoie l'objet Response complet (JSON + en-têtes)."""
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response