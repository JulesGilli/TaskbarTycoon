"""Lecture, écriture et migration des sauvegardes.

Règle d'or : une sauvegarde d'une ancienne version doit toujours se charger.
Pour changer le format, augmenter SAVE_VERSION et ajouter une fonction dans MIGRATIONS
qui transforme la version N en N+1.
"""
import base64
import json
import os
import shutil
import time
import zlib

SAVE_VERSION = 10


def save_dir():
    # Dans le dossier utilisateur plutôt qu'AppData : les installations "packagées" de Python
    # virtualisent AppData, ce qui donnerait des sauvegardes différentes selon le lanceur.
    return os.environ.get("TASKBAR_TYCOON_DIR") or os.path.join(os.path.expanduser("~"), ".taskbar_tycoon")


def save_path():
    return os.path.join(save_dir(), "save.json")


def _v1_to_v2(d):
    """v2 : ajout des statistiques (estimées à partir de ce qu'on sait déjà)."""
    levels = [s.get("lvl", 1) for s in d.get("slots", []) if isinstance(s, dict)]
    d.setdefault("stats", {})
    d["stats"].setdefault("max_level", max(levels, default=0))
    d["stats"].setdefault("buildings_built", len(levels))
    d["stats"].setdefault("perks_bought", sum(int(v) for v in d.get("perks", {}).values()))
    return d


def _v2_to_v3(d):
    """v3 : Transcendance (reliques) et compteur de renaissances toutes transcendances confondues."""
    d.setdefault("relics", 0)
    d.setdefault("relics_total", 0)
    d.setdefault("relic_perks", {})
    d.setdefault("transcendences", 0)
    d.setdefault("stats", {}).setdefault("rebirths_total", int(d.get("rebirths", 0)))
    return d


def _v3_to_v4(d):
    """v4 : succès (débloqués rétroactivement au premier lancement)."""
    d.setdefault("achievements", {})
    d.setdefault("stats", {}).setdefault("best_sold_level", 0)
    return d


def _v4_to_v5(d):
    """v5 : coffres de plans et cartes. Un coffre offert par succès déjà débloqué."""
    d.setdefault("cards", {})
    d.setdefault("equipped", [])
    d.setdefault("chests", len(d.get("achievements") or {}))
    d.setdefault("fragments", 0)
    d.setdefault("pity", 0)
    d.setdefault("chests_bought_run", 0)
    return d


def _v5_to_v6(d):
    """v6 : évolutions de bâtiments (palier "t" dans les cases, formes découvertes)."""
    d.setdefault("forms_seen", [])
    return d


def _v6_to_v7(d):
    """v7 : biomes de renaissance (la partie en cours continue en Plaine)."""
    d.setdefault("biome", "plains")
    d.setdefault("biome_offers", [])
    d.setdefault("biomes_seen", [])
    return d


def _v7_to_v8(d):
    """v8 : automatisation (réglages, disposition mémorisée pour l'Architecte)."""
    d.setdefault("auto", {})
    d.setdefault("layout", [])
    d.setdefault("layout_pending", [])
    return d


def _v8_to_v9(d):
    """v9 : défis (en cours et réussis)."""
    d.setdefault("challenge", None)
    d.setdefault("challenges_done", {})
    return d


def _v9_to_v10(d):
    """v10 : progression (fonctionnalités débloquées, tutoriel). Rattrapées au chargement."""
    d.setdefault("unlocked", {})
    d.setdefault("hints_done", [])
    return d


MIGRATIONS = {1: _v1_to_v2, 2: _v2_to_v3, 3: _v3_to_v4, 4: _v4_to_v5, 5: _v5_to_v6, 6: _v6_to_v7,
              7: _v7_to_v8, 8: _v8_to_v9, 9: _v9_to_v10}


def migrate(d):
    v = int(d.get("version", 1))
    while v < SAVE_VERSION:
        d = MIGRATIONS[v](d)
        v += 1
    d["version"] = SAVE_VERSION
    return d


def load_save():
    """Renvoie les données migrées, ou None s'il n'y a pas de sauvegarde lisible."""
    path = save_path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except Exception:
        try:
            os.replace(path, path + ".corrupt")
        except Exception:
            pass
        return None
    v = int(data.get("version", 1))
    if v < SAVE_VERSION:
        try:   # copie de l'ancienne version avant de la convertir
            shutil.copyfile(path, os.path.join(save_dir(), f"save.v{v}.bak"))
        except Exception:
            pass
    return migrate(data)


def write_save(data):
    os.makedirs(save_dir(), exist_ok=True)
    data = dict(data, version=SAVE_VERSION)
    tmp = save_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, save_path())


# ----- sauvegardes de secours -----
BACKUPS_KEPT = 10


def backups_dir():
    return os.path.join(save_dir(), "backups")


def backup_save(tag="auto"):
    """Copie horodatée de la sauvegarde actuelle ; seules les BACKUPS_KEPT plus récentes sont gardées."""
    if not os.path.exists(save_path()):
        return None
    os.makedirs(backups_dir(), exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(backups_dir(), f"save-{stamp}-{tag}.json")
    n = 1
    while os.path.exists(dest):         # deux sauvegardes dans la même seconde
        n += 1
        dest = os.path.join(backups_dir(), f"save-{stamp}-{tag}-{n}.json")
    shutil.copyfile(save_path(), dest)
    files = sorted(f for f in os.listdir(backups_dir()) if f.startswith("save-") and f.endswith(".json"))
    for old in files[:-BACKUPS_KEPT]:
        try:
            os.remove(os.path.join(backups_dir(), old))
        except OSError:
            pass
    return dest


# ----- export / import en texte (presse-papiers) -----
EXPORT_PREFIX = "TT1:"


def export_text(data):
    """Texte compact à coller ailleurs : préfixe + JSON compressé en base64."""
    raw = json.dumps(dict(data, version=SAVE_VERSION), separators=(",", ":")).encode("utf-8")
    return EXPORT_PREFIX + base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def import_text(text):
    """Inverse d'export_text ; renvoie les données migrées ou lève ValueError."""
    text = (text or "").strip()
    if not text.startswith(EXPORT_PREFIX):
        raise ValueError("ce n'est pas une sauvegarde Taskbar Tycoon")
    try:
        data = json.loads(zlib.decompress(base64.b64decode(text[len(EXPORT_PREFIX):])).decode("utf-8"))
    except Exception as ex:
        raise ValueError("sauvegarde illisible ou incomplète") from ex
    if not isinstance(data, dict) or "money" not in data:
        raise ValueError("sauvegarde illisible ou incomplète")
    return migrate(data)
