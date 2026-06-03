"""
チーム分けロジックモジュール
アルゴリズムを差し替え可能な設計にしています。
"""
import random
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Any

from config import RANK_VALUES, TEAM_SIZE, ALGORITHM_BALANCED, ALGORITHM_RANDOM

logger = logging.getLogger(__name__)

# 型エイリアス
Player = Dict[str, Any]  # {"discord_id": ..., "username": ..., "rank": ...}
TeamPair = Tuple[List[Player], List[Player]]  # (team1, team2)


# =============================================
# 基底クラス（新アルゴリズムはこれを継承）
# =============================================
class BaseTeamBuilder(ABC):
    """チーム分けアルゴリズムの基底クラス"""

    @property
    @abstractmethod
    def name(self) -> str:
        """アルゴリズム名"""
        ...

    @abstractmethod
    def build(self, players: List[Player]) -> TeamPair:
        """
        プレイヤーリストを2チームに分割して返す。
        players の長さは REQUIRED_PLAYERS（6人）保証。
        """
        ...

    def _rank_value(self, player: Player) -> int:
        return RANK_VALUES.get(player["rank"], 0)

    def _team_score(self, team: List[Player]) -> int:
        return sum(self._rank_value(p) for p in team)


# =============================================
# アルゴリズム①: ランク均等分け
# =============================================
class BalancedTeamBuilder(BaseTeamBuilder):
    """
    両チームのランク合計点をできるだけ均等にする。
    総当たりで最もスコア差が小さい組み合わせを選択。
    6人のとき C(6,3)/2 = 10通りを全探索。
    """

    @property
    def name(self) -> str:
        return ALGORITHM_BALANCED

    def build(self, players: List[Player]) -> TeamPair:
        from itertools import combinations

        best_diff = float("inf")
        best_pair: TeamPair = ([], [])

        n = len(players)
        half = n // 2
        ids = list(range(n))

        for combo in combinations(ids, half):
            team1 = [players[i] for i in combo]
            team2 = [players[i] for i in ids if i not in combo]
            diff = abs(self._team_score(team1) - self._team_score(team2))
            if diff < best_diff:
                best_diff = diff
                best_pair = (team1, team2)

        logger.info(
            f"[Balanced] score_diff={best_diff} "
            f"team1={[p['rank'] for p in best_pair[0]]} "
            f"team2={[p['rank'] for p in best_pair[1]]}"
        )
        return best_pair


# =============================================
# アルゴリズム②: ランダム
# =============================================
class RandomTeamBuilder(BaseTeamBuilder):
    """プレイヤーをシャッフルして均等2チームに分割"""

    @property
    def name(self) -> str:
        return ALGORITHM_RANDOM

    def build(self, players: List[Player]) -> TeamPair:
        shuffled = players.copy()
        random.shuffle(shuffled)
        half = len(shuffled) // 2
        team1 = shuffled[:half]
        team2 = shuffled[half:]
        logger.info(f"[Random] team1={[p['username'] for p in team1]}")
        return (team1, team2)


# =============================================
# ファクトリー（アルゴリズム管理）
# =============================================
class TeamBuilderFactory:
    """
    登録済みアルゴリズムの管理と生成を担当。
    新アルゴリズムは register() で追加するだけでOK。
    """

    _registry: Dict[str, BaseTeamBuilder] = {}

    @classmethod
    def register(cls, builder: BaseTeamBuilder) -> None:
        cls._registry[builder.name] = builder
        logger.debug(f"Algorithm registered: {builder.name}")

    @classmethod
    def get(cls, name: str) -> BaseTeamBuilder:
        if name not in cls._registry:
            raise ValueError(
                f"未知のアルゴリズム: {name}. "
                f"使用可能: {list(cls._registry.keys())}"
            )
        return cls._registry[name]

    @classmethod
    def available(cls) -> List[str]:
        return list(cls._registry.keys())


# デフォルトアルゴリズムを登録
TeamBuilderFactory.register(BalancedTeamBuilder())
TeamBuilderFactory.register(RandomTeamBuilder())


# =============================================
# 公開API
# =============================================
def build_teams(
    players: List[Player],
    algorithm: str = ALGORITHM_BALANCED
) -> TeamPair:
    """
    プレイヤーリストを受け取りチーム分けして返す。

    Args:
        players: プレイヤー辞書のリスト（REQUIRED_PLAYERS人必要）
        algorithm: アルゴリズム名 ("balanced" or "random")

    Returns:
        (team1, team2) のタプル
    """
    builder = TeamBuilderFactory.get(algorithm)
    return builder.build(players)
