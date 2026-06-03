"""
設定ファイル
環境変数または直接編集で設定を管理します。
"""
import os
from dataclasses import dataclass, field
from typing import List

# =============================================
# ランク設定（#コンパス）
# =============================================
RANKS = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"]
RANK_VALUES = {rank: i for i, rank in enumerate(RANKS)}  # S1=0, S9=8

# =============================================
# チーム設定
# =============================================
TEAM_SIZE = 3          # 1チームの人数
NUM_TEAMS = 2          # チーム数
REQUIRED_PLAYERS = TEAM_SIZE * NUM_TEAMS  # 試合に必要な人数（6人）

# =============================================
# アルゴリズム
# =============================================
ALGORITHM_BALANCED = "balanced"   # ランク均等
ALGORITHM_RANDOM = "random"       # ランダム
DEFAULT_ALGORITHM = ALGORITHM_BALANCED

# =============================================
# データベース
# =============================================
DB_PATH = os.getenv("DB_PATH", "compass_bot.db")

# =============================================
# Discord設定
# =============================================
BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
COMMAND_PREFIX = "/"

# 管理者ロール名（このロールを持つユーザーが管理コマンドを使用可能）
ADMIN_ROLES: List[str] = ["管理者", "Admin", "Moderator"]

# =============================================
# メッセージ設定
# =============================================
EMBED_COLOR_SUCCESS = 0x00FF88   # 緑
EMBED_COLOR_ERROR = 0xFF4444     # 赤
EMBED_COLOR_INFO = 0x4488FF      # 青
EMBED_COLOR_MATCH = 0xFFAA00     # オレンジ（試合結果）
