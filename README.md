# ingestion_raw — TP1 Staging et ingestion (Vélib' Métropole)

- **Auteur :** Niels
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
