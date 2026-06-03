"""
歓迎Cog
新規メンバー参加時に歓迎メッセージをDMで送信します。
"""
import logging
import discord
from discord.ext import commands

from config import EMBED_COLOR_SUCCESS

logger = logging.getLogger(__name__)

# 自己紹介チャンネル名（サーバーに合わせて変更）
INTRO_CHANNEL_NAME = "自己紹介"


class WelcomeCog(commands.Cog, name="歓迎"):
    """新規メンバーへの歓迎メッセージを管理するCog"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """メンバーがサーバーに参加したときに呼ばれる"""
        guild = member.guild
        intro_channel = discord.utils.get(guild.text_channels, name=INTRO_CHANNEL_NAME)
        intro_mention = intro_channel.mention if intro_channel else f"#{INTRO_CHANNEL_NAME}"

        # ① 歓迎メッセージ
        embed = discord.Embed(
            title=f"🎉 ようこそ、{member.display_name} さん！",
            description=(
                f"**{guild.name}** へようこそ！\n"
                f"このサーバーは#コンパス ク〆ギルドの拠点です。\n"
                f"募集や大会など気軽に参加してくださいね！\n"
                f"それではぜひ！ク〆鯖を楽しんで！🦈"
            ),
            color=EMBED_COLOR_SUCCESS
        )
        embed.set_thumbnail(url=member.display_avatar.url)

        # ② ランク登録のお願い
        embed.add_field(
            name="🏅 ランクを登録しよう",
            value=(
                "チーム分けに参加するには、ランクの登録が必要です。\n"
                "以下のコマンドで登録してください：\n"
                "> `/qc_register <ランク>`\n"
                "> 例: `/qc_register S5`\n\n"
                "ランクは **S1〜S9** から選べます。"
            ),
            inline=False
        )

        embed.set_footer(text="登録後は /qc_join でチーム分けに参加できます！")

        # 自己紹介テンプレート（コピー用）
        template = (
            "📋 **自己紹介テンプレート（コピーして使ってね！）**\n"
            "```\n"
            "名前：\n"
            "Discord名：\n"
            "コンパス名：\n"
            "ロール：\n"
            "デキレ：\n"
            "一言：\n"
            "```"
        )

        # DMで送信、失敗したらWelcomeチャンネルに送信
        try:
            await member.send(embed=embed)
            await member.send(template)
            logger.info(f"歓迎DMを送信: {member.display_name}")
        except discord.Forbidden:
            logger.warning(f"DMを送れませんでした。Welcomeチャンネルに送信します: {member.display_name}")
            welcome_channel = discord.utils.get(guild.text_channels, name="welcome")
            if welcome_channel:
                try:
                    await welcome_channel.send(content=member.mention, embed=embed)
                    await welcome_channel.send(template)
                    logger.info(f"Welcomeチャンネルに歓迎メッセージを送信: {member.display_name}")
                except discord.Forbidden:
                    logger.error(f"Welcomeチャンネルへの送信権限がありません")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(WelcomeCog(bot))
