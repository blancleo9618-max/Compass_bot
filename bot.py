"""
#コンパス チーム分けBot
エントリーポイント
"""
import asyncio
import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
import discord
from discord.ext import commands

import database as db
from config import BOT_TOKEN

# =============================================
# ロギング設定
# =============================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


# =============================================
# Botクラス
# =============================================
class CompassBot(commands.Bot):
    """#コンパス チーム分けBot"""

    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True  # メンバー情報の取得に必要
        super().__init__(
            command_prefix="!",  # スラッシュコマンド主体なので実質未使用
            intents=intents,
            help_command=None,
        )

    async def setup_hook(self) -> None:
        """Bot起動時の初期化処理"""
        # データベース初期化
        db.initialize_db()
        logger.info("Database ready.")

        # Cogの読み込み
        await self._load_cogs()

        # スラッシュコマンドをグローバル同期
        await self.tree.sync()
        logger.info("Slash commands synced.")

    async def _load_cogs(self) -> None:
        """cogs/ ディレクトリ内の全Cogを自動ロード"""
        cogs_dir = Path(__file__).parent / "cogs"
        for cog_path in sorted(cogs_dir.glob("*.py")):
            if cog_path.stem.startswith("_"):
                continue
            module = f"cogs.{cog_path.stem}"
            try:
                await self.load_extension(module)
                logger.info(f"Loaded cog: {module}")
            except Exception as e:
                logger.error(f"Failed to load cog {module}: {e}", exc_info=True)

    async def on_ready(self) -> None:
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")
        await self.change_presence(
            activity=discord.Game(name="#コンパス チーム分け | /join で参加")
        )

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error: discord.app_commands.AppCommandError
    ) -> None:
        """グローバルエラーハンドラ"""
        logger.error(f"Command error in {interaction.command}: {error}", exc_info=True)
        msg = "コマンド実行中にエラーが発生しました。管理者に報告してください。"
        embed = discord.Embed(title="❌ エラー", description=msg, color=0xFF4444)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
        except Exception:
            pass


# =============================================
# エントリーポイント
# =============================================
async def main() -> None:
    token = BOT_TOKEN
    if token == "YOUR_BOT_TOKEN_HERE":
        logger.error(
            "Bot tokenが設定されていません。\n"
            "環境変数 DISCORD_BOT_TOKEN を設定するか、config.py の BOT_TOKEN を編集してください。"
        )
        sys.exit(1)

    bot = CompassBot()
    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
