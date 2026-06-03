"""
ヘルプCog
/qc_help でコマンド一覧を表示します。
"""
import logging
import discord
from discord import app_commands
from discord.ext import commands

from config import EMBED_COLOR_INFO

logger = logging.getLogger(__name__)


class HelpCog(commands.Cog, name="ヘルプ"):

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="qc_help", description="コマンド一覧を表示します")
    async def help(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📖 #コンパス チーム分けBot コマンド一覧",
            color=EMBED_COLOR_INFO
        )

        embed.add_field(
            name="👤 プレイヤー登録",
            value=(
                "`/qc_register <ランク>` … ランクを登録（S1〜S9）\n"
                "`/qc_update_rank <ランク>` … ランクを更新\n"
                "`/qc_profile [ユーザー]` … プロフィール表示\n"
                "`/qc_players` … 登録プレイヤー一覧\n"
                "`/qc_unregister` … 登録を削除"
            ),
            inline=False
        )

        embed.add_field(
            name="⚔️ 試合・チーム分け",
            value=(
                "`/qc_join` … チーム分けキューに参加\n"
                "`/qc_leave` … キューから離脱\n"
                "`/qc_queue` … 現在のキュー確認\n"
                "`/qc_start_match [algorithm]` … チーム分け実行（6人必要）\n"
                "`/qc_result <試合ID> <勝チーム>` … 試合結果を記録\n"
                "`/qc_match_history [件数]` … 試合履歴表示"
            ),
            inline=False
        )

        embed.add_field(
            name="🔧 管理者コマンド",
            value=(
                "`/qc_admin_register <ユーザー> <ランク>` … ユーザーを登録・更新\n"
                "`/qc_clear_queue` … キューを強制リセット"
            ),
            inline=False
        )

        embed.add_field(
            name="🏅 ランク一覧",
            value="S1 / S2 / S3 / S4 / S5 / S6 / S7 / S8 / S9",
            inline=False
        )

        embed.add_field(
            name="🎲 チーム分けアルゴリズム",
            value=(
                "`balanced` … 両チームのランクが均等になるように分ける\n"
                "`random` … ランダムに分ける"
            ),
            inline=False
        )

        embed.set_footer(text="[ ] は省略可能、< > は必須項目です")
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(HelpCog(bot))
