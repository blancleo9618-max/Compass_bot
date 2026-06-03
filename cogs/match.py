"""
試合・チーム分けCog
/join, /leave, /queue, /start_match, /result, /match_history コマンド
"""
import json
import logging
import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional

import database as db
from team_builder import build_teams, TeamBuilderFactory
from config import (
    REQUIRED_PLAYERS, TEAM_SIZE,
    ALGORITHM_BALANCED, ALGORITHM_RANDOM,
    ADMIN_ROLES,
    EMBED_COLOR_SUCCESS, EMBED_COLOR_ERROR, EMBED_COLOR_INFO, EMBED_COLOR_MATCH
)

logger = logging.getLogger(__name__)


def is_admin(interaction: discord.Interaction) -> bool:
    if not interaction.guild:
        return False
    user_roles = {r.name for r in interaction.user.roles}
    return bool(user_roles & set(ADMIN_ROLES))


class MatchCog(commands.Cog, name="試合管理"):
    """キュー管理・チーム分け・試合結果を担当するCog"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ------------------------------------------------------------------
    # /join  ※参加表明
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_join", description="チーム分けの参加キューに入ります")
    async def join(self, interaction: discord.Interaction):
        user = interaction.user
        guild_id = str(interaction.guild_id)

        # 登録チェック
        player = db.get_player(str(user.id))
        if not player:
            embed = discord.Embed(
                title="❌ 未登録",
                description="先に `/qc_register` でランクを登録してください。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        success = db.join_queue(str(user.id), guild_id)
        queue = db.get_queue(guild_id)

        if not success:
            embed = discord.Embed(
                title="⚠️ 参加済み",
                description="すでにキューに参加しています。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        embed = discord.Embed(
            title="✅ キュー参加",
            description=f"**{user.display_name}**（{player['rank']}）がキューに参加しました！",
            color=EMBED_COLOR_SUCCESS
        )
        embed.add_field(
            name=f"参加者 ({len(queue)}/{REQUIRED_PLAYERS})",
            value=_format_queue(queue),
            inline=False
        )
        if len(queue) >= REQUIRED_PLAYERS:
            embed.add_field(
                name="🎉 人数が揃いました！",
                value="`/qc_start_match` でチーム分けを開始してください。",
                inline=False
            )
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /leave  ※キュー離脱
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_leave", description="キューから離脱します")
    async def leave(self, interaction: discord.Interaction):
        user = interaction.user
        guild_id = str(interaction.guild_id)
        success = db.leave_queue(str(user.id), guild_id)

        if success:
            queue = db.get_queue(guild_id)
            embed = discord.Embed(
                title="👋 キュー離脱",
                description=f"**{user.display_name}** がキューから離脱しました。",
                color=EMBED_COLOR_INFO
            )
            embed.add_field(
                name=f"残り参加者 ({len(queue)}/{REQUIRED_PLAYERS})",
                value=_format_queue(queue) if queue else "（なし）",
                inline=False
            )
        else:
            embed = discord.Embed(
                title="❌ 未参加",
                description="キューに参加していません。",
                color=EMBED_COLOR_ERROR
            )
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /queue  ※現在のキュー確認
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_queue", description="現在のキュー参加者を表示します")
    async def queue_status(self, interaction: discord.Interaction):
        guild_id = str(interaction.guild_id)
        queue = db.get_queue(guild_id)

        embed = discord.Embed(
            title=f"📋 現在のキュー ({len(queue)}/{REQUIRED_PLAYERS})",
            color=EMBED_COLOR_INFO
        )
        embed.description = _format_queue(queue) if queue else "参加者がいません。`/join` で参加してください。"

        remaining = REQUIRED_PLAYERS - len(queue)
        if remaining > 0:
            embed.set_footer(text=f"あと {remaining} 人で試合開始できます")
        else:
            embed.set_footer(text="✅ 人数が揃いました！ /start_match でチーム分け開始")
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /start_match [algorithm]  ※チーム分け実行
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_start_match", description="チーム分けを実行します（6人必要）")
    @app_commands.describe(algorithm="チーム分けアルゴリズム（デフォルト: balanced）")
    @app_commands.choices(algorithm=[
        app_commands.Choice(name="ランク均等 (balanced)", value=ALGORITHM_BALANCED),
        app_commands.Choice(name="ランダム (random)",      value=ALGORITHM_RANDOM),
    ])
    async def start_match(
        self,
        interaction: discord.Interaction,
        algorithm: str = ALGORITHM_BALANCED
    ):
        guild_id = str(interaction.guild_id)
        queue = db.get_queue(guild_id)

        if len(queue) < REQUIRED_PLAYERS:
            embed = discord.Embed(
                title="❌ 人数不足",
                description=f"チーム分けには {REQUIRED_PLAYERS} 人必要です。（現在: {len(queue)} 人）",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 先頭 REQUIRED_PLAYERS 人でチーム分け
        participants = queue[:REQUIRED_PLAYERS]
        team1, team2 = build_teams(participants, algorithm)

        # DBに保存
        match_id = db.save_match(
            guild_id=guild_id,
            algorithm=algorithm,
            team1=[p["discord_id"] for p in team1],
            team2=[p["discord_id"] for p in team2],
        )

        # キューをクリア
        db.clear_queue(guild_id)

        # 結果Embed
        algo_label = "ランク均等" if algorithm == ALGORITHM_BALANCED else "ランダム"
        embed = discord.Embed(
            title=f"⚔️ チーム分け結果（試合 #{match_id}）",
            description=f"アルゴリズム: **{algo_label}**",
            color=EMBED_COLOR_MATCH
        )
        embed.add_field(
            name=f"🔵 チーム1（スコア: {_team_score(team1)}）",
            value=_format_team(team1),
            inline=True
        )
        embed.add_field(
            name=f"🔴 チーム2（スコア: {_team_score(team2)}）",
            value=_format_team(team2),
            inline=True
        )
        embed.add_field(
            name="試合結果の記録",
            value=f"`/qc_result {match_id} 1` または `/qc_result {match_id} 2` で勝チームを記録",
            inline=False
        )

        # 余ったプレイヤーをキューに戻す
        leftover = queue[REQUIRED_PLAYERS:]
        if leftover:
            for p in leftover:
                db.join_queue(p["discord_id"], guild_id)
            names = ", ".join(p["username"] for p in leftover)
            embed.set_footer(text=f"次の試合待ち: {names}")

        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /result <match_id> <winner_team>  ※試合結果記録
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_result", description="試合の勝利チームを記録します")
    @app_commands.describe(
        match_id="試合ID（チーム分け時に表示）",
        winner="勝利チーム番号 (1 or 2)"
    )
    @app_commands.choices(winner=[
        app_commands.Choice(name="チーム1 🔵", value=1),
        app_commands.Choice(name="チーム2 🔴", value=2),
    ])
    async def result(
        self,
        interaction: discord.Interaction,
        match_id: int,
        winner: int
    ):
        match = db.get_match(match_id)
        if not match:
            embed = discord.Embed(
                title="❌ 試合が見つかりません",
                description=f"試合ID **{match_id}** は存在しません。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if match["winner_team"]:
            embed = discord.Embed(
                title="⚠️ 結果登録済み",
                description=f"試合 #{match_id} はすでに結果が記録されています。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 結果保存
        db.finish_match(match_id, winner)

        # 勝敗統計を更新
        team1_ids = json.loads(match["team1"])
        team2_ids = json.loads(match["team2"])
        for pid in team1_ids:
            db.update_player_stats(pid, win=(winner == 1))
        for pid in team2_ids:
            db.update_player_stats(pid, win=(winner == 2))

        winner_label = "🔵 チーム1" if winner == 1 else "🔴 チーム2"
        embed = discord.Embed(
            title=f"🏆 試合 #{match_id} 結果記録",
            description=f"勝利チーム: **{winner_label}**",
            color=EMBED_COLOR_SUCCESS
        )
        embed.set_footer(text="プレイヤーの勝敗統計を更新しました")
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /match_history  ※最近の試合履歴
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_match_history", description="最近の試合履歴を表示します")
    @app_commands.describe(count="表示件数（最大10）")
    async def match_history(
        self,
        interaction: discord.Interaction,
        count: Optional[int] = 5
    ):
        count = max(1, min(count, 10))
        guild_id = str(interaction.guild_id)
        matches = db.get_recent_matches(guild_id, limit=count)

        if not matches:
            embed = discord.Embed(
                title="📜 試合履歴",
                description="まだ試合が行われていません。",
                color=EMBED_COLOR_INFO
            )
            await interaction.response.send_message(embed=embed)
            return

        embed = discord.Embed(
            title=f"📜 試合履歴（直近{len(matches)}件）",
            color=EMBED_COLOR_INFO
        )
        for m in matches:
            winner = m["winner_team"]
            result_str = f"{'🔵チーム1' if winner == 1 else '🔴チーム2'} 勝利" if winner else "未確定"
            algo_label = "均等" if m["algorithm"] == ALGORITHM_BALANCED else "ランダム"
            embed.add_field(
                name=f"#{m['id']} | {m['created_at'][:10]} | {algo_label}",
                value=result_str,
                inline=False
            )
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /clear_queue  ※管理者専用
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_clear_queue", description="[管理者] キューを強制リセットします")
    async def clear_queue(self, interaction: discord.Interaction):
        if not is_admin(interaction):
            embed = discord.Embed(
                title="❌ 権限不足",
                description="このコマンドは管理者ロールが必要です。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        db.clear_queue(str(interaction.guild_id))
        embed = discord.Embed(
            title="🗑️ キューリセット",
            description="キューをリセットしました。",
            color=EMBED_COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed)


# =============================================
# ヘルパー関数
# =============================================

def _format_queue(queue: list) -> str:
    if not queue:
        return "（なし）"
    return "\n".join(
        f"{i+1}. **{p['username']}** — {p['rank']}"
        for i, p in enumerate(queue)
    )


def _format_team(team: list) -> str:
    return "\n".join(
        f"**{p['username']}** — {p['rank']}"
        for p in team
    )


def _team_score(team: list) -> int:
    from config import RANK_VALUES
    return sum(RANK_VALUES.get(p["rank"], 0) for p in team)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MatchCog(bot))
