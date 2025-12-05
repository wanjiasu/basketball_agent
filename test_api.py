import os
import json
from datetime import datetime
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("API_FOOTBALL_KEY")
BASE_URL = "https://v1.basketball.api-sports.io"


def get_standing_away(league_id=12, season=None, team_id=None):
    """
    通过联赛id、赛季和客队id获取该球队在该赛季的 standing 信息（直接调用 /standings）。

    Args:
        league_id (int): 联赛id，默认 12（NBA）。
        season (str): 赛季，例如 "2025-2026"。必填。
        team_id (int): 客队id。

    Returns:
        dict: 包含客队积分榜信息的字典，仅保留关键字段：
            - position (int): 排名（最强特征之一，用于预测强弱差距）
            - games_win_total (int): 胜场数（基本实力）
            - games_lose_total (int): 负场数
            - games_win_percentage (float): 胜率（标准化战绩值）
            - points_for (int): 总得分（过滤进攻能力）
            - points_against (int): 总失分（防守能力）
            - form (str): 近期状态走势（短期趋势因素）
            - group_name (str): 判断是联盟排名还是分区排名
            - stage (str): 确认是常规赛或季后赛
            - description (str): 当前排名影响（如晋级季后赛）

    Raises:
        RuntimeError: 当缺少 API key、缺少 season 或 API 返回错误时抛出。
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    if not season:
        raise RuntimeError("season is required")
    url = f"{BASE_URL}/standings"
    headers = {"x-apisports-key": API_KEY}
    params = {"league": league_id, "season": season}
    if team_id:
        params["team"] = team_id
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get("response") if isinstance(data, dict) else []
    entries = []
    for part in resp or []:
        if isinstance(part, list):
            entries.extend(part)
        elif isinstance(part, dict):
            entries.append(part)
    if not entries:
        return {}
    def is_conference(e):
        g = e.get("group") or {}
        n = g.get("name")
        return isinstance(n, str) and "conference" in n.lower()
    target = None
    for e in entries:
        if is_conference(e):
            target = e
            break
    if target is None:
        target = entries[0]
    games = target.get("games") or {}
    win = games.get("win") or {}
    lose = games.get("lose") or {}
    points = target.get("points") or {}
    def to_int(v):
        try:
            return int(v) if v is not None else None
        except Exception:
            return None
    def to_float(v):
        try:
            return float(v) if v is not None else None
        except Exception:
            return None
    return {
        "position": to_int(target.get("position")),
        "games_win_total": to_int(win.get("total")),
        "games_lose_total": to_int(lose.get("total")),
        "games_win_percentage": to_float(win.get("percentage")),
        "points_for": to_int(points.get("for")),
        "points_against": to_int(points.get("against")),
        "form": target.get("form"),
        "group_name": (target.get("group") or {}).get("name"),
        "stage": target.get("stage"),
        "description": target.get("description"),
    }

if __name__ == "__main__":
    print(json.dumps(get_standing_away(league_id=12, season="2025-2026", team_id=141), ensure_ascii=False, indent=2))
