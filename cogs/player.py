"""
プレイヤー管理Cog
/register, /update_rank, /unregister, /profile, /players コマンド
"""
import logging
import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional

import database as db
from config import (
    RANKS, ADMIN_ROLES,
    EMBED_COLOR_SUCCESS, EMBED_COLOR_ERROR, EMBED_COLOR_INFO
)

logger = logging.getLogger(__name__)


def is_admin(interaction: discord.Interaction) -> bool:
    """管理者ロールを持つか確認"""
    if not interaction.guild:
        return False
    user_roles = {r.name for r in interaction.user.roles}
    return bool(user_roles & set(ADMIN_ROLES))


class PlayerCog(commands.Cog, name="プレイヤー管理"):
    """プレイヤーの登録・確認・削除を管理するCog"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ------------------------------------------------------------------
    # /register <rank>
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_register", description="自分のランクを登録します")
    @app_commands.describe(rank="ランク (S1〜S9)")
    @app_commands.choices(rank=[
        app_commands.Choice(name=r, value=r) for r in RANKS
    ])
    async def register(self, interaction: discord.Interaction, rank: str):
        user = interaction.user
        success = db.upsert_player(
            discord_id=str(user.id),
            username=user.display_name,
            rank=rank
        )
        if success:
            embed = discord.Embed(
                title="✅ 登録完了",
                description=f"**{user.display_name}** をランク **{rank}** で登録しました！",
                color=EMBED_COLOR_SUCCESS
            )
        else:
            embed = discord.Embed(
                title="❌ エラー",
                description="登録に失敗しました。ランクを確認してください。",
                color=EMBED_COLOR_ERROR
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ------------------------------------------------------------------
    # /update_rank <rank>  ※本人のみ更新
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_update_rank", description="自分のランクを更新します")
    @app_commands.describe(rank="新しいランク (S1〜S9)")
    @app_commands.choices(rank=[
        app_commands.Choice(name=r, value=r) for r in RANKS
    ])
    async def update_rank(self, interaction: discord.Interaction, rank: str):
        user = interaction.user
        player = db.get_player(str(user.id))
        if not player:
            embed = discord.Embed(
                title="❌ 未登録",
                description="先に `/qc_register` でランクを登録してください。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        old_rank = player["rank"]
        db.upsert_player(str(user.id), user.display_name, rank)
        embed = discord.Embed(
            title="✅ ランク更新",
            description=f"**{user.display_name}** のランクを **{old_rank}** → **{rank}** に更新しました！",
            color=EMBED_COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ------------------------------------------------------------------
    # /profile [user]  ※自分または他プレイヤーのプロフィール表示
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_profile", description="プレイヤーのプロフィールを表示します")
    @app_commands.describe(user="確認したいユーザー（省略すると自分）")
    async def profile(
        self,
        interaction: discord.Interaction,
        user: Optional[discord.Member] = None
    ):
        target = user or interaction.user
        player = db.get_player(str(target.id))
        if not player:
            embed = discord.Embed(
                title="❌ 未登録",
                description=f"**{target.display_name}** はまだ登録されていません。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        total = player["wins"] + player["losses"]
        winrate = f"{player['wins'] / total * 100:.1f}%" if total > 0 else "N/A"

        embed = discord.Embed(
            title=f"🎮 {player['username']} のプロフィール",
            color=EMBED_COLOR_INFO
        )
        embed.add_field(name="ランク", value=f"**{player['rank']}**", inline=True)
        embed.add_field(name="勝利数", value=str(player["wins"]), inline=True)
        embed.add_field(name="敗北数", value=str(player["losses"]), inline=True)
        embed.add_field(name="勝率", value=winrate, inline=True)
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /players  ※全プレイヤー一覧
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_players", description="登録済みプレイヤー一覧を表示します")
    async def players(self, interaction: discord.Interaction):
        all_players = db.get_all_players()
        if not all_players:
            embed = discord.Embed(
                title="📋 プレイヤー一覧",
                description="まだ登録されているプレイヤーがいません。",
                color=EMBED_COLOR_INFO
            )
            await interaction.response.send_message(embed=embed)
            return

        lines = []
        for p in all_players:
            total = p["wins"] + p["losses"]
            wr = f"{p['wins']/total*100:.0f}%" if total > 0 else "-"
            lines.append(f"`{p['rank']:2}` **{p['username']}** ({p['wins']}勝{p['losses']}敗 / {wr})")

        embed = discord.Embed(
            title=f"📋 登録プレイヤー一覧（{len(all_players)}人）",
            description="\n".join(lines),
            color=EMBED_COLOR_INFO
        )
        await interaction.response.send_message(embed=embed)

    # ------------------------------------------------------------------
    # /unregister [user]  ※本人 or 管理者が削除
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_unregister", description="プレイヤー登録を削除します（管理者は他ユーザーも可）")
    @app_commands.describe(user="削除するユーザー（管理者のみ指定可）")
    async def unregister(
        self,
        interaction: discord.Interaction,
        user: Optional[discord.Member] = None
    ):
        if user and not is_admin(interaction):
            embed = discord.Embed(
                title="❌ 権限不足",
                description="他のユーザーの登録を削除するには管理者ロールが必要です。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        target = user or interaction.user
        deleted = db.delete_player(str(target.id))
        if deleted:
            embed = discord.Embed(
                title="🗑️ 登録削除",
                description=f"**{target.display_name}** の登録を削除しました。",
                color=EMBED_COLOR_SUCCESS
            )
        else:
            embed = discord.Embed(
                title="❌ 未登録",
                description=f"**{target.display_name}** は登録されていません。",
                color=EMBED_COLOR_ERROR
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ------------------------------------------------------------------
    # /admin_register <user> <rank>  ※管理者専用
    # ------------------------------------------------------------------
    @app_commands.command(name="qc_admin_register", description="[管理者] 指定ユーザーのランクを登録・更新します")
    @app_commands.describe(user="対象ユーザー", rank="ランク (S1〜S9)")
    @app_commands.choices(rank=[
        app_commands.Choice(name=r, value=r) for r in RANKS
    ])
    async def admin_register(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        rank: str
    ):
        if not is_admin(interaction):
            embed = discord.Embed(
                title="❌ 権限不足",
                description="このコマンドは管理者ロールが必要です。",
                color=EMBED_COLOR_ERROR
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        db.upsert_player(str(user.id), user.display_name, rank)
        embed = discord.Embed(
            title="✅ 管理者登録",
            description=f"**{user.display_name}** をランク **{rank}** で登録しました。",
            color=EMBED_COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(PlayerCog(bot))
