#!/usr/bin/env python3
import base64
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "input" / "corrente"
ARCHIVE_DIR = BASE_DIR / "input" / "archivio"
LOG_DIR = BASE_DIR / "log_aggiornamenti"
DIST_DIR = BASE_DIR / "dist"
OPERATORI_FILE = BASE_DIR / "operatori.json"
TEMPLATE_FILE = BASE_DIR / "template.html"
OUTPUT_HTML = DIST_DIR / "index.html"
SNAPSHOT_FILE = ARCHIVE_DIR / "ultimo_snapshot_normalizzato.json"

FILE_PILOTA = INPUT_DIR / "Reschio_importazione_pilota_302.xlsx"
FILE_REVOCATE = INPUT_DIR / "Reschio_296_revocate_con_nominativi.xlsx"
FILE_VECCHIE = INPUT_DIR / "Reschio_323_targhe_vecchie.xlsx"


def norm_targa(val) -> str:
    if pd.isna(val):
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(val).upper().strip())


def clean_str(val) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "nat") else s


def parse_bool(val) -> int:
    if pd.isna(val):
        return 0
    s = str(val).strip().lower()
    return 1 if s in ("1", "true", "si", "sì", "yes", "y", "1.0") else 0


def parse_date_iso(val) -> str:
    if pd.isna(val):
        return ""
    if isinstance(val, (datetime, pd.Timestamp)):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    if not s or s.lower() in ("nan", "nat", "none"):
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:19], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:10]


def load_and_merge() -> list[dict]:
    if not FILE_PILOTA.exists():
        raise FileNotFoundError(f"File principale mancante: {FILE_PILOTA}")

    df_pilota = pd.read_excel(FILE_PILOTA)
    records = {}

    for _, row in df_pilota.iterrows():
        targa = norm_targa(row.get("Targa"))
        if not targa:
            continue
        status_raw = clean_str(row.get("Status")).lower()
        stato = "attivo"
        if "revoc" in status_raw:
            stato = "revocato"
        elif "sosp" in status_raw:
            stato = "sospeso"

        records[targa] = {
            "t": targa,
            "tv": "",
            "n": clean_str(row.get("Nominativo")) or clean_str(row.get("Task Name")),
            "st": stato,
            "p3": parse_bool(row.get("Parcheggio -3")),
            "vo": 0,
            "c": clean_str(row.get("Codice")),
            "b": clean_str(row.get("Bollino")),
            "m": clean_str(row.get("Marca")),
            "mo": clean_str(row.get("Modello")),
            "col": clean_str(row.get("Colore")),
            "r": clean_str(row.get("Ruolo")),
            "rep": clean_str(row.get("Reparto")),
            "sd": parse_date_iso(row.get("Start Date")),
            "dd": parse_date_iso(row.get("Due Date")),
            "note": clean_str(row.get("Note di revisione")),
        }

    if FILE_VECCHIE.exists():
        df_vecchie = pd.read_excel(FILE_VECCHIE)
        for _, row in df_vecchie.iterrows():
            targa = norm_targa(row.get("Targa"))
            targa_vecchia = norm_targa(row.get("Targa vecchia"))
            vo = parse_bool(row.get("Verifica obbligatoria"))
            note_v = clean_str(row.get("Note di revisione"))
            if targa in records:
                if targa_vecchia:
                    records[targa]["tv"] = targa_vecchia
                if vo:
                    records[targa]["vo"] = 1
                if note_v and not records[targa]["note"]:
                    records[targa]["note"] = note_v
            elif targa:
                status_raw = clean_str(row.get("Status")).lower()
                stato = "revocato" if "revoc" in status_raw else ("sospeso" if "sosp" in status_raw else "attivo")
                records[targa] = {
                    "t": targa,
                    "tv": targa_vecchia,
                    "n": clean_str(row.get("Nominativo")) or clean_str(row.get("Task Name")),
                    "st": stato,
                    "p3": parse_bool(row.get("Parcheggio -3")),
                    "vo": vo,
                    "c": clean_str(row.get("Codice")),
                    "b": clean_str(row.get("Bollino")),
                    "m": clean_str(row.get("Marca")),
                    "mo": clean_str(row.get("Modello")),
                    "col": clean_str(row.get("Colore")),
                    "r": clean_str(row.get("Ruolo")),
                    "rep": clean_str(row.get("Reparto")),
                    "sd": parse_date_iso(row.get("Start Date")),
                    "dd": parse_date_iso(row.get("Due Date")),
                    "note": note_v,
                }

    if FILE_REVOCATE.exists():
        df_rev = pd.read_excel(FILE_REVOCATE)
        for _, row in df_rev.iterrows():
            targa = norm_targa(row.get("Targa"))
            if not targa:
                continue
            note_r = clean_str(row.get("Note di revisione"))
            if targa in records:
                records[targa]["st"] = "revocato"
                if note_r:
                    records[targa]["note"] = f"{records[targa]['note']} | {note_r}".strip(" |")
            else:
                records[targa] = {
                    "t": targa,
                    "tv": "",
                    "n": clean_str(row.get("Nominativo")) or clean_str(row.get("Task Name")),
                    "st": "revocato",
                    "p3": parse_bool(row.get("Parcheggio -3")),
                    "vo": 0,
                    "c": "",
                    "b": "",
                    "m": "",
                    "mo": "",
                    "col": "",
                    "r": "",
                    "rep": "",
                    "sd": "",
                    "dd": "",
                    "note": note_r,
                }

    return [records[k] for k in sorted(records.keys())]


def compute_diff(new_list: list[dict]) -> tuple[dict, str]:
    new_map = {r["t"]: r for r in new_list}
    old_map = {}
    if SNAPSHOT_FILE.exists():
        old_data = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
        old_map = {r["t"]: r for r in old_data}

    added = sorted(set(new_map) - set(old_map))
    removed = sorted(set(old_map) - set(new_map))
    modified = []
    for t in sorted(set(new_map) & set(old_map)):
        if new_map[t] != old_map[t]:
            modified.append(t)

    counts = {"attivo": 0, "sospeso": 0, "revocato": 0, "p3": 0}
    for r in new_list:
        counts[r["st"]] = counts.get(r["st"], 0) + 1
        if r["p3"] == 1:
            counts["p3"] += 1

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        f"=== REPORT AGGIORNAMENTO TARGHE RESCHIO ({ts}) ===",
        f"Totale veicoli elaborati: {len(new_list)}",
        f"  - Attivi:   {counts['attivo']}",
        f"  - Sospesi:  {counts['sospeso']}",
        f"  - Revocati: {counts['revocato']}",
        f"  - Abilitati Parcheggio -3: {counts['p3']}",
        "Differenze rispetto allo snapshot precedente:",
        f"  + Aggiunte:   {len(added)}",
        f"  ~ Modificate: {len(modified)}",
        f"  - Rimosse:    {len(removed)}",
    ]
    if added:
        lines.append(f"  Dettaglio aggiunte: {', '.join(added[:30])}{' ...' if len(added) > 30 else ''}")
    if modified:
        lines.append(f"  Dettaglio modificate: {', '.join(modified[:30])}{' ...' if len(modified) > 30 else ''}")
    if removed:
        lines.append(f"  Dettaglio rimosse: {', '.join(removed[:30])}{' ...' if len(removed) > 30 else ''}")

    summary_text = "\n".join(lines)
    stats = {"added": added, "modified": modified, "removed": removed, "counts": counts}
    return stats, summary_text


def derive_kek(username: str, password: str, salt: bytes, iterations: int = 600_000) -> bytes:
    secret = f"{username.strip().lower()}:{password}".encode("utf-8")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(secret)


def encrypt_bundle(records: list[dict], operatori_cfg: dict) -> dict:
    dek = os.urandom(32)
    data_iv = os.urandom(12)
    plaintext = json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ciphertext = AESGCM(dek).encrypt(data_iv, plaintext, None)

    iterations = 600_000
    wrapped_keys = {}
    for op in operatori_cfg.get("operatori", []):
        if not op.get("attivo", False):
            continue
        uname = op["username"].strip()
        pwd = op["password"]
        if not uname or not pwd:
            continue
        user_id = hashlib.sha256(uname.lower().encode("utf-8")).hexdigest()[:16]
        salt = os.urandom(16)
        wrap_iv = os.urandom(12)
        kek = derive_kek(uname, pwd, salt, iterations)
        wrapped_dek = AESGCM(kek).encrypt(wrap_iv, dek, None)
        wrapped_keys[user_id] = {
            "s": base64.b64encode(salt).decode("ascii"),
            "iv": base64.b64encode(wrap_iv).decode("ascii"),
            "wk": base64.b64encode(wrapped_dek).decode("ascii"),
            "r": op.get("ruolo", "Operatore"),
        }

    if not wrapped_keys:
        raise ValueError("Nessun operatore attivo trovato in operatori.json")

    return {
        "v": 1,
        "alg": "AES-256-GCM",
        "kdf": "PBKDF2-SHA256",
        "iter": iterations,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "count": len(records),
        "audit_url": operatori_cfg.get("audit_webhook_url", ""),
        "iv": base64.b64encode(data_iv).decode("ascii"),
        "ct": base64.b64encode(ciphertext).decode("ascii"),
        "users": wrapped_keys,
    }


def main():
    auto_yes = "--yes" in sys.argv
    if not OPERATORI_FILE.exists():
        raise FileNotFoundError(f"Manca il file credenziali: {OPERATORI_FILE}")
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Manca il template HTML: {TEMPLATE_FILE}")

    records = load_and_merge()
    _, report = compute_diff(records)
    print("\n" + report + "\n")

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_name = LOG_DIR / f"diff_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    log_name.write_text(report + "\n", encoding="utf-8")
    print(f"Report salvato in: {log_name}")

    if not auto_yes:
        ans = input("Confermi la generazione cifrata e la sovrascrittura di dist/index.html? [s/N]: ").strip().lower()
        if ans not in ("s", "si", "sì", "y", "yes"):
            print("Operazione annullata. Nessun file di output modificato.")
            return

    operatori_cfg = json.loads(OPERATORI_FILE.read_text(encoding="utf-8"))
    bundle = encrypt_bundle(records, operatori_cfg)

    tpl = TEMPLATE_FILE.read_text(encoding="utf-8")
    bundle_json = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    if "__ENCRYPTED_BUNDLE__" not in tpl:
        raise ValueError("Segnaposto __ENCRYPTED_BUNDLE__ non trovato in template.html")

    final_html = tpl.replace("__ENCRYPTED_BUNDLE__", bundle_json)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(final_html, encoding="utf-8")

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Build completata con successo: {OUTPUT_HTML}")
    print(f"Operatori abilitati nel bundle: {len(bundle['users'])}")


if __name__ == "__main__":
    main()
