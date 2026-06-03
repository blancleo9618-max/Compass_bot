"""
データベース管理モジュール
PostgreSQL（Railway）対応版
"""
import logging
import os
from contextlib import contextmanager
from datetime import datetime
from typing import Optional, List, Dict, Any

import psycopg2
import psycopg2.extras
from psycopg2 import IntegrityError

from config import RANKS

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")


@contextmanager
def get_connection():
    """PostgreSQL接続のコンテキストマネージャー"""
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_db() -> None:
    """データベースの初期化（テーブル作成）"""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS players (
                    discord_id   TEXT PRIMARY KEY,
                    username     TEXT NOT NULL,
                    rank         TEXT NOT NULL,
                    wins         INTEGER DEFAULT 0,
                    losses       INTEGER DEFAULT 0,
                    created_at   TEXT NOT NULL,
                    updated_at   TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS matches (
                    id           SERIAL PRIMARY KEY,
                    algorithm    TEXT NOT NULL,
                    team1        TEXT NOT NULL,
                    team2        TEXT NOT NULL,
                    winner_team  INTEGER,
                    guild_id     TEXT NOT NULL,
                    created_at   TEXT NOT NULL,
                    finished_at  TEXT
                );

                CREATE TABLE IF NOT EXISTS queue (
                    discord_id   TEXT NOT NULL,
                    guild_id     TEXT NOT NULL,
                    joined_at    TEXT NOT NULL,
                    PRIMARY KEY (discord_id, guild_id),
                    FOREIGN KEY (discord_id) REFERENCES players(discord_id)
                );

                CREATE INDEX IF NOT EXISTS idx_matches_guild ON matches(guild_id);
                CREATE INDEX IF NOT EXISTS idx_queue_guild   ON queue(guild_id);
            """)
    logger.info("Database initialized.")


# =============================================
# プレイヤー操作
# =============================================

def upsert_player(discord_id: str, username: str, rank: str) -> bool:
    if rank not in RANKS:
        return False
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO players (discord_id, username, rank, wins, losses, created_at, updated_at)
                VALUES (%s, %s, %s, 0, 0, %s, %s)
                ON CONFLICT (discord_id) DO UPDATE SET
                    username   = EXCLUDED.username,
                    rank       = EXCLUDED.rank,
                    updated_at = EXCLUDED.updated_at
            """, (discord_id, username, rank, now, now))
    return True


def get_player(discord_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM players WHERE discord_id = %s", (discord_id,))
            row = cur.fetchone()
    return dict(row) if row else None


def get_all_players() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM players ORDER BY rank DESC")
            rows = cur.fetchall()
    return [dict(r) for r in rows]


def delete_player(discord_id: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM players WHERE discord_id = %s", (discord_id,))
            return cur.rowcount > 0


def update_player_stats(discord_id: str, win: bool) -> None:
    col = "wins" if win else "losses"
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE players SET {col} = {col} + 1, updated_at = %s WHERE discord_id = %s",
                (now, discord_id)
            )


# =============================================
# キュー操作
# =============================================

def join_queue(discord_id: str, guild_id: str) -> bool:
    try:
        now = datetime.utcnow().isoformat()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO queue (discord_id, guild_id, joined_at) VALUES (%s, %s, %s)",
                    (discord_id, guild_id, now)
                )
        return True
    except IntegrityError:
        return False


def leave_queue(discord_id: str, guild_id: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM queue WHERE discord_id = %s AND guild_id = %s",
                (discord_id, guild_id)
            )
            return cur.rowcount > 0


def get_queue(guild_id: str) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT q.discord_id, q.joined_at, p.username, p.rank
                FROM queue q
                JOIN players p ON q.discord_id = p.discord_id
                WHERE q.guild_id = %s
                ORDER BY q.joined_at ASC
            """, (guild_id,))
            rows = cur.fetchall()
    return [dict(r) for r in rows]


def clear_queue(guild_id: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM queue WHERE guild_id = %s", (guild_id,))


# =============================================
# 試合操作
# =============================================

def save_match(guild_id: str, algorithm: str, team1: List[str], team2: List[str]) -> int:
    import json
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO matches (algorithm, team1, team2, guild_id, created_at)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """, (algorithm, json.dumps(team1), json.dumps(team2), guild_id, now))
            return cur.fetchone()[0]


def finish_match(match_id: int, winner_team: int) -> bool:
    if winner_team not in (1, 2):
        return False
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE matches SET winner_team = %s, finished_at = %s WHERE id = %s
            """, (winner_team, now, match_id))
            return cur.rowcount > 0


def get_match(match_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM matches WHERE id = %s", (match_id,))
            row = cur.fetchone()
    return dict(row) if row else None


def get_recent_matches(guild_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM matches WHERE guild_id = %s
                ORDER BY created_at DESC LIMIT %s
            """, (guild_id, limit))
            rows = cur.fetchall()
    return [dict(r) for r in rows]
