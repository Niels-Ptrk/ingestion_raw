# ingestion_raw — TP1 Staging et ingestion (Vélib' Métropole)

- **Auteur :** [À COMPLÉTER : Ton Prénom Nom]
- **Dépôt SQL requis :** `CI-SQL` — nécessite les scripts jusqu'à `sql/001_init_staging.sql` appliqués sur le schéma `staging`.

## 1. API choisie

- **Source :** Vélib' Métropole (Open Data — statut temps réel des stations)
- **URL :** `https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_status.json`
- **Où se trouve la liste d'objets :** sous la clé `data.stations` (`data["data"]["stations"]`)
- **Champ identifiant un objet :** `station_id`

## 2. Installation et lancement

### Appliquer le squelette SQL (dépôt `CI-SQL`)
Ouvrir `sql/001_init_staging.sql` dans SQL Developer sous la connexion `oracle-free-staging` et exécuter le script avec `F5`.

### Configurer et lancer l'ingestion (dépôt `ingestion_raw`)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Renseigner les identifiants staging dans .env (jamais commité)

python -m ingest.velib
```

### Lancer le test unitaire d'idempotence
```powershell
python -m unittest discover -s tests
```

## 3. Vérification des frontières du schéma (Partie 2.3)

| Connexion | Requête | Résultat obtenu |
| :--- | :--- | :--- |
| `oracle-free-staging` | `SELECT count(*) FROM velib_raw;` | `0` |
| `oracle-free-admin` | `SELECT count(*) FROM staging.velib_raw;` | `0` |
| `oracle-free-integration` | `SELECT count(*) FROM staging.velib_raw;` | `ORA-00942: table or view does not exist` |

## 4. Trois lancements successifs et contrôle en base (Partie 3.1)

### Sortie console des 3 exécutions
```text
[À COMPLÉTER : coller les 3 lignes affichées par python -m ingest.velib]
```
*(Si quelques nouvelles lignes apparaissent au 2e ou 3e lancement, c'est normal : l'API Vélib' est mise à jour en temps réel dès que l'état d'une station change, ce qui modifie son `payload_hash`).*

### Résultat de la requête `GROUP BY run_id`
```sql
SELECT run_id, count(*) AS lignes, min(ingested_at) AS debut
FROM velib_raw
GROUP BY run_id
ORDER BY debut;
```
```text
[À COMPLÉTER : coller le résultat de SQL Developer]
```

## 5. Test de panne réseau (Partie 3.2)

- **Ce qu'il s'est passé au lancement sans réseau / avec une fausse URL :**
  [À COMPLÉTER : coller l'erreur obtenue, ex. `requests.exceptions.ConnectionError` / `HTTPError` grâce à `raise_for_status()`, le script a planté avant d'appeler `store()`].
- **Contenu de la base pour ce `run_id` :**
  `0` ligne insérée pour ce `run_id` (l'appel HTTP ayant échoué avant `store()`, aucune insertion n'a été tentée, et grâce au `commit()` unique en fin de `store()`, il n'y a jamais d'écriture partielle).
- **Action à mener le lendemain matin face à cette erreur :**
  Vérifier la disponibilité de l'API source (code HTTP, DNS/réseau, éventuel changement d'URL ou de contrat JSON), corriger le problème réseau/URL si nécessaire, puis simplement **relancer `python -m ingest.velib`** : le pipeline étant idempotent grâce à `UNIQUE (source, external_id, payload_hash)`, la reprise est sans risque de doublon.
