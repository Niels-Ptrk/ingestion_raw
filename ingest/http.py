import random
import time
import requests

RETRYABLE_STATUS_CODES = {429}  # + tous les 5xx (500 <= status < 600)


def _extract_api_message(response: requests.Response) -> str:
    """Récupère un message d'erreur lisible depuis le JSON ou le texte de l'API."""
    try:
        payload = response.json()
        if isinstance(payload, dict) and "message" in payload:
            return str(payload["message"])
    except ValueError:
        pass
    return response.text[:200] or response.reason


def _compute_delay(attempt: int, base_delay: float, response: requests.Response | None) -> float:
    """Calcule le délai avant le prochain essai : Retry-After ou backoff exponentiel avec jitter."""
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after is not None:
            try:
                return min(60.0, max(0.0, float(retry_after)))
            except ValueError:
                pass

    exp_delay = base_delay * (2 ** (attempt - 1))
    jitter = random.uniform(0.0, 0.5 * exp_delay)
    return min(60.0, exp_delay + jitter)


def get_with_retry(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 10,
    max_attempts: int = 5,
    base_delay: float = 1.0,
) -> requests.Response:
    """Appelle une URL en GET avec retry uniquement sur erreurs transitoires."""
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        response: requests.Response | None = None
        try:
            response = requests.get(url, headers=headers, timeout=timeout)

            if response.status_code < 400:
                return response

            is_transient = (
                response.status_code in RETRYABLE_STATUS_CODES
                or 500 <= response.status_code < 600
            )
            api_msg = _extract_api_message(response)
            err = requests.HTTPError(
                f"HTTP {response.status_code} sur {url} : {api_msg}",
                response=response,
            )

            # Erreur définitive (ex: 401, 403, 404) -> jamais réessayée
            if not is_transient:
                raise err

            last_error = err

        except requests.RequestException as exc:
            # Si c'est une HTTPError définitive levée ci-dessus, on ne réessaie pas
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                code = exc.response.status_code
                if code not in RETRYABLE_STATUS_CODES and not (500 <= code < 600):
                    raise
            last_error = exc

        if attempt == max_attempts:
            break

        delay = _compute_delay(attempt, base_delay, response)
        print(f"[retry {attempt}/{max_attempts}] attente {delay:.2f}s suite à : {last_error}")
        time.sleep(delay)

    raise requests.RequestException(
        f"Abandon après {max_attempts} tentatives sur {url} : {last_error}"
    ) from last_error