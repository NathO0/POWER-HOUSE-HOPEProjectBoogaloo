#!/usr/bin/env python3
"""S3-DBA-06: back up the team database, and practise restoring it on a SECOND database.

Usage:
  python db/backup_restore.py backup                         # writes backups/hope_YYYYMMDD_HHMMSS.dump (+ a counts file)
  python db/backup_restore.py restore backups/FILE.dump --yes   # restores into RESTORE_DATABASE_URL (never the team database)
  python db/backup_restore.py verify  backups/FILE.dump         # compares row counts in RESTORE_DATABASE_URL with the backup's
  Add --dry-run to backup or restore to see the exact command without running it.
  Add --clean to restore to replace what is already in the second database.

Settings in .env:
  DATABASE_URL          the team database (backup only reads from it)
  RESTORE_DATABASE_URL  a SECOND, separate database to restore into (restore and verify)

Needs pg_dump and pg_restore (the PostgreSQL client tools) on this computer. No Docker needed.
The backup file holds everything in the database, including password hashes and personal data:
keep it private, and never commit it (the backups/ folder must be in .gitignore).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import psycopg2
from dotenv import load_dotenv

BACKUP_DIR = Path("backups")
SCHEMAS = ("public", "supabase_migrations")      # the team's tables, and the migration history
EXTENSIONS = ("pg_trgm", "pgcrypto")             # needed by the indexes and functions; installed in the "extensions" schema

INSTALL_HELP = """  Windows: install PostgreSQL from postgresql.org (only the "Command Line Tools" are needed), then add its bin
           folder (for example C:\\Program Files\\PostgreSQL\\16\\bin) to PATH and open a NEW terminal.
  Mac:     brew install libpq   then   brew link --force libpq
  Linux:   sudo apt install postgresql-client"""


def die(message, code=1):
    print(message)
    sys.exit(code)


def parse_url(url):
    p = urlparse(url)
    if p.scheme not in ("postgres", "postgresql") or not p.hostname:
        die("The connection string is not valid. It should start with postgresql:// (see .env.example).")
    return {"host": p.hostname, "port": p.port or 5432, "user": unquote(p.username or ""),
            "password": unquote(p.password or ""), "dbname": (p.path or "/postgres").lstrip("/") or "postgres"}


def project_ref(info):
    """The Supabase project id, taken from the user (postgres.<ref>) or the host (db.<ref>.supabase.co)."""
    m = re.match(r"^postgres\.([a-z0-9]+)$", info["user"])
    if m:
        return m.group(1)
    m = re.match(r"^db\.([a-z0-9]+)\.supabase\.co$", info["host"])
    return m.group(1) if m else None


def same_database(a, b):
    ra, rb = project_ref(a), project_ref(b)
    if ra and rb:
        return ra == rb
    return (a["host"], a["port"], a["dbname"], a["user"]) == (b["host"], b["port"], b["dbname"], b["user"])


def pg_env(info):
    """libpq settings, so the password is never written on the command line."""
    local = info["host"] in ("localhost", "127.0.0.1", "::1")
    env = {"PGHOST": info["host"], "PGPORT": str(info["port"]), "PGUSER": info["user"],
           "PGPASSWORD": info["password"], "PGDATABASE": info["dbname"], "PGSSLMODE": "prefer" if local else "require"}
    return {**os.environ, **env}


def need_tool(name):
    path = shutil.which(name)
    if not path:
        die(f"{name} was not found on this computer. It is part of the PostgreSQL client tools:\n{INSTALL_HELP}")
    return path


def tool_major(tool):
    out = subprocess.run([tool, "--version"], capture_output=True, text=True).stdout
    m = re.search(r"\)\s*(\d+)", out) or re.search(r"(\d+)\.\d+", out)
    return int(m.group(1)) if m else 0


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def table_counts(conn):
    cur = conn.cursor()
    cur.execute("select table_schema, table_name from information_schema.tables "
                "where table_type = 'BASE TABLE' and table_schema in ('public', 'supabase_migrations') order by 1, 2")
    counts = {}
    for schema, name in cur.fetchall():
        cur.execute(f"select count(*) from {quote(schema)}.{quote(name)}")
        counts[f"{schema}.{name}"] = cur.fetchone()[0]
    return counts


def human_size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024


def show(cmd, info):
    print("  " + " ".join(cmd))
    print(f"  (connecting to {info['host']}:{info['port']} as {info['user']}, database {info['dbname']}; password hidden)")


def folder_is_ignored():
    """False only when we are sure backups/ is NOT ignored by git. If git is not available, we cannot tell."""
    try:
        rc = subprocess.run(["git", "check-ignore", "-q", str(BACKUP_DIR) + "/"], capture_output=True).returncode
    except (OSError, FileNotFoundError):
        return True
    return rc != 1


def cmd_backup(args):
    load_dotenv()
    url = os.environ.get("DATABASE_URL") or die("DATABASE_URL is missing. Copy .env.example to .env and fill it in.")
    info = parse_url(url)
    tool = need_tool("pg_dump")
    if not folder_is_ignored():
        die("The backups/ folder is not in .gitignore. A backup holds password hashes and personal data and must never\n"
            "be committed. Add this line to .gitignore, then run the backup again:\n  backups/")
    BACKUP_DIR.mkdir(exist_ok=True)
    dump = BACKUP_DIR / f"hope_{datetime.datetime.now():%Y%m%d_%H%M%S}.dump"
    cmd = [tool, "--format=custom", "--no-owner"] + [f"--schema={s}" for s in SCHEMAS] + [f"--file={dump}"]
    print("Backup command:")
    show(cmd, info)
    if args.dry_run:
        print("\nDry run: nothing was run.")
        return 0

    conn = psycopg2.connect(url)
    cur = conn.cursor()
    cur.execute("show server_version_num")
    server, client = int(cur.fetchone()[0]) // 10000, tool_major(tool)
    if client < server:
        conn.close()
        die(f"pg_dump is version {client} but the database is version {server}. pg_dump must be the same version or newer.\n"
            f"Install a newer PostgreSQL client:\n{INSTALL_HELP}")
    counts = table_counts(conn)
    conn.close()

    result = subprocess.run(cmd, env=pg_env(info), capture_output=True, text=True)
    if result.returncode != 0:
        dump.unlink(missing_ok=True)
        die("The backup FAILED. pg_dump said:\n" + (result.stderr or "(nothing)").strip())
    Path(str(dump) + ".counts.json").write_text(json.dumps(counts, indent=2), encoding="utf-8")
    print(f"\nBackup written: {dump}  ({human_size(dump.stat().st_size)})")
    print(f"Row counts saved: {dump}.counts.json  ({len(counts)} tables, {sum(counts.values())} rows)")
    print("\nThis file holds password hashes and personal data. Keep it private, never commit it, and delete old copies.")
    return 0


def cmd_verify(args, target_info=None, target_url=None):
    load_dotenv()
    if target_url is None:
        target_url = os.environ.get("RESTORE_DATABASE_URL") or die("RESTORE_DATABASE_URL is missing (see .env.example).")
    counts_file = Path(str(args.file) + ".counts.json")
    if not counts_file.exists():
        die(f"{counts_file} was not found. It is written next to the backup file when the backup is made.")
    expected = json.loads(counts_file.read_text(encoding="utf-8"))
    conn = psycopg2.connect(target_url)
    actual = table_counts(conn)
    conn.close()
    print(f"\n{'table':42} {'backup':>10} {'restored':>10}")
    print("-" * 66)
    bad = 0
    for name in sorted(set(expected) | set(actual)):
        e, a = expected.get(name), actual.get(name)
        flag = "" if e == a else "   <-- DIFFERENT"
        bad += e != a
        print(f"{name:42} {e if e is not None else '-':>10} {a if a is not None else '-':>10}{flag}")
    print("\n" + ("PASS  Every table has the same number of rows as the backup." if not bad
                  else f"FAIL  {bad} table(s) differ. See the notes in the S3-DBA-06 addendum."))
    return 0 if not bad else 1


def cmd_restore(args):
    load_dotenv()
    target_url = os.environ.get("RESTORE_DATABASE_URL") or die(
        "RESTORE_DATABASE_URL is missing. A restore only ever goes into a SECOND database. Add its connection string\n"
        "to .env (see .env.example).")
    target = parse_url(target_url)
    source_url = os.environ.get("DATABASE_URL")
    if source_url and same_database(parse_url(source_url), target):
        die("REFUSED: RESTORE_DATABASE_URL points to the same database as DATABASE_URL (the team database).\n"
            "A restore must go into a different, separate database.")
    dump = Path(args.file)
    if not dump.exists():
        die(f"{dump} was not found.")
    if not args.yes and not args.dry_run:
        die(f"This will restore {dump} into database '{target['dbname']}' on {target['host']}.\n"
            "Add --yes to confirm that this is the SECOND database and not the team database.")
    tool = need_tool("pg_restore")
    cmd = [tool, "--no-owner"] + (["--clean", "--if-exists"] if args.clean else []) + [f"--dbname={target['dbname']}", str(dump)]
    if args.dry_run:
        print("Restore command (a --no-acl option is added automatically if the target has no 'anon' role):")
        show(cmd, target)
        print("\nDry run: nothing was run.")
        return 0

    conn = psycopg2.connect(target_url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("select count(*) from information_schema.tables where table_schema = 'public' and table_type = 'BASE TABLE'")
    existing = cur.fetchone()[0]
    if existing and not args.clean:
        conn.close()
        die(f"The target database already has {existing} table(s) in 'public'. Restore into an empty database, or add --clean\n"
            "to replace what is there (only on the SECOND database).")
    cur.execute("create schema if not exists extensions")
    for ext in EXTENSIONS:
        cur.execute(f"create extension if not exists {ext} with schema extensions")
    cur.execute("select count(*) from pg_roles where rolname = 'anon'")
    if cur.fetchone()[0] == 0:
        cmd.insert(2, "--no-acl")
        print("Note: the target has no 'anon' role (it is not a Supabase project), so access rights are not restored.")
    conn.close()

    print("Restore command:")
    show(cmd, target)
    result = subprocess.run(cmd, env=pg_env(target), capture_output=True, text=True)
    tail = [line for line in (result.stderr or "").strip().splitlines() if line][-15:]
    if tail:
        print("\npg_restore messages (last lines):")
        print("\n".join("  " + line for line in tail))
    print("\nRestore finished" + ("." if result.returncode == 0 else f" with errors (exit code {result.returncode}). Read the messages above;"
                                  " some are harmless (for example an object that already exists)."))
    print("Checking the result against the backup ...")
    return cmd_verify(args, target_info=target, target_url=target_url)


def main():
    parser = argparse.ArgumentParser(description="Back up and restore the team database.")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("backup", help="back up the team database")
    b.add_argument("--dry-run", action="store_true", help="show the command, run nothing")
    r = sub.add_parser("restore", help="restore a backup into the SECOND database")
    r.add_argument("file", help="the .dump file")
    r.add_argument("--yes", action="store_true", help="confirm this is the second database")
    r.add_argument("--clean", action="store_true", help="replace what is already in the second database")
    r.add_argument("--dry-run", action="store_true", help="show the command, run nothing")
    v = sub.add_parser("verify", help="compare row counts in the second database with the backup")
    v.add_argument("file", help="the .dump file")
    args = parser.parse_args()
    sys.exit({"backup": cmd_backup, "restore": cmd_restore, "verify": cmd_verify}[args.command](args))


if __name__ == "__main__":
    main()
