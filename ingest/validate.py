RESEAUX_AUTORISES = {
    "SAINT-QUENTIN-EN-YVELINES",
    "CENTRE ET SUD YVELINES",
    "IDF EXPRESS OUEST",
    "VELIZY-VALLEES",
    "GRAND VERSAILLES",
    "POISSY-LES MUREAUX",
    "SOIREE",
}


def validate_bus_line(item: dict) -> tuple[bool, str | None]:
    """Vérifie 4 règles de qualité avant l'entrée en staging.
    Renvoie (True, None) si valide, sinon (False, raison_du_rejet)."""

    # Règle 1 : Champs obligatoires (id présent et ligne non vide)
    if item.get("id") is None:
        return False, "Champ obligatoire manquant : id"
    ligne = item.get("ligne")
    if not isinstance(ligne, str) or not ligne.strip():
        return False, "Champ obligatoire manquant ou vide : ligne"

    # Règle 2 : Types attendus (pmr booléen, shape_len numérique)
    pmr = item.get("pmr")
    if not isinstance(pmr, bool):
        return False, f"Type invalide pour pmr : attendu bool, reçu {type(pmr).__name__} ({pmr!r})"

    shape_len = item.get("shape_len")
    if not isinstance(shape_len, (int, float)) or isinstance(shape_len, bool):
        return False, f"Type invalide pour shape_len : reçu {shape_len!r}"

    # Règle 3 : Borne numérique (la longueur d'une ligne doit être > 0)
    if shape_len <= 0:
        return False, f"Borne invalide : shape_len={shape_len} (doit être > 0)"

    # Règle 4 : Liste de valeurs permises (réseau officiel)
    reseau = item.get("reseau")
    if reseau not in RESEAUX_AUTORISES:
        return False, f"Valeur non autorisée pour reseau : {reseau!r}"

    return True, None