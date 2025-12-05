import os
import json
from datetime import datetime
import requests
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()

API_KEY = os.getenv("API_FOOTBALL_KEY")
BASE_URL = "https://v1.basketball.api-sports.io"

@tool
def get_basic_game_info(game_id: int, timezone="UTC")->dict:
    """
    通过比赛id（game_id）获取比赛的基本信息。

    Args:
        game_id (int): 比赛id。
        timezone (str): 时区，默认 "UTC"。

    Returns:
        dict: 
            - game_id (int): 比赛id
            - game_date (str): 比赛时间（ISO8601）
            - time_zone (str): 返回的时区
            - venue (dict|None): 场馆信息
            - home_id (int): 主队id
            - home_name (str): 主队名称
            - away_id (int): 客队id
            - away_name (str): 客队名称

    Raises:
        RuntimeError: 当缺少 API key 或 API 返回错误时抛出。
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    url = f"{BASE_URL}/games"
    headers = {"x-apisports-key": API_KEY}
    params = {"id": game_id, "timezone": "UTC"}
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get('response') if isinstance(data, dict) else []
    g = resp[0] if isinstance(resp, list) and resp else {}
    teams = g.get('teams') or {}
    th = teams.get('home') or {}
    ta = teams.get('away') or {}
    return {
        'game_id': g.get('id'),
        'game_date': g.get('date'),
        'time_zone': g.get('timezone'),
        'venue': g.get('venue'),
        'home_id': th.get('id'),
        'home_name': th.get('name'),
        'away_id': ta.get('id'),
        'away_name': ta.get('name'),
    }

@tool
def get_odds(game_id):
    """
    通过 /odds 接口获取四家庄家的 Home/Away 赔率。

    Args:
        game_id (int): 比赛id。

    Returns:
        dict: {
            'Bet365': {'id': 4, 'home': float|None, 'away': float|None},
            'Pinnacle (Pncl)': {'id': 12, 'home': float|None, 'away': float|None},
            'William Hill': {'id': 26, 'home': float|None, 'away': float|None},
            'Ladbrokes': {'id': 16, 'home': float|None, 'away': float|None},
        }
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    url = f"{BASE_URL}/odds"
    headers = {"x-apisports-key": API_KEY}
    params = {"game": game_id}
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get('response') if isinstance(data, dict) else []
    target_ids = {4: 'Bet365', 12: 'Pinnacle (Pncl)', 26: 'William Hill', 16: 'Ladbrokes'}
    result = {name: {'id': bid, 'home': None, 'away': None} for bid, name in target_ids.items()}
    def to_float(s):
        try:
            return float(s)
        except Exception:
            return None
    books = []
    if isinstance(resp, list) and resp:
        first = resp[0] if isinstance(resp[0], dict) else {}
        books = first.get('bookmakers') or []
    for bm in books:
        bid = bm.get('id')
        if bid not in target_ids:
            continue
        bets = bm.get('bets') or []
        for b in bets:
            if (b.get('id') == 2) or (b.get('name') == 'Home/Away'):
                vals = b.get('values') or []
                home_odd = None
                away_odd = None
                for v in vals:
                    if v.get('value') == 'Home':
                        home_odd = to_float(v.get('odd'))
                    elif v.get('value') == 'Away':
                        away_odd = to_float(v.get('odd'))
                name = target_ids[bid]
                result[name]['home'] = home_odd
                result[name]['away'] = away_odd
                break
    filtered = {k: v for k, v in result.items() if not (v['home'] is None and v['away'] is None)}
    return filtered

@tool
def get_last_num_matches_away(team_id, last_num=10, season='2025-2026', timezone="UTC"):
    """
    获取客场球队最近N场比赛的表现情况。

    Args:
        team_id (int): 客队id。
        last_num (int): 最近N场比赛，默认10场。

    Returns:
        dict: 聚合指标与逐场明细，结构如下：
            - team_id (int), team_name (str)
            - sample_size (int), completed_count (int)
            - wins (int), losses (int)
            - points_for_total (int), points_against_total (int)
            - points_for_avg (float|None), points_against_avg (float|None)
            - home_count (int), away_count (int)
            - recent_form (List[str|None]): 最近N场的W/L/D（按时间倒序）

    Raises:
        RuntimeError: 当找不到数据文件或数据结构异常时抛出。
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    url = f"{BASE_URL}/games"
    headers = {"x-apisports-key": API_KEY}
    if season is None:
        su = f"{BASE_URL}/seasons"
        sh = {"x-apisports-key": API_KEY}
        sr = requests.get(su, headers=sh, timeout=30)
        sr.raise_for_status()
        sd = sr.json()
        sl = sd.get("response") if isinstance(sd, dict) else []
        if isinstance(sl, list) and sl:
            season = sl[-1]
    params = {"team": team_id, "timezone": timezone}
    if season:
        params["season"] = season
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get('response') if isinstance(data, dict) else []
    def to_int(v):
        try:
            return int(v)
        except Exception:
            return None
    def parse_dt(s):
        if isinstance(s, str):
            try:
                s2 = s.replace('Z', '+00:00')
                return datetime.fromisoformat(s2)
            except Exception:
                return None
        return None
    games_all = []
    team_name = None
    for g in resp or []:
        teams = g.get('teams') or {}
        th = teams.get('home') or {}
        ta = teams.get('away') or {}
        if th.get('id') != team_id and ta.get('id') != team_id:
            continue
        if th.get('id') == team_id:
            team_name = team_name or th.get('name')
        elif ta.get('id') == team_id:
            team_name = team_name or ta.get('name')
        scores = g.get('scores') or {}
        sh = scores.get('home') or {}
        sa = scores.get('away') or {}
        ht = to_int(sh.get('total'))
        at = to_int(sa.get('total'))
        is_home = (th.get('id') == team_id)
        team_total = ht if is_home else at
        opp_total = at if is_home else ht
        result = None
        if isinstance(team_total, int) and isinstance(opp_total, int):
            if team_total > opp_total:
                result = 'W'
            elif team_total < opp_total:
                result = 'L'
            else:
                result = 'D'
        games_all.append({
            'game_id': g.get('id'),
            'date': g.get('date'),
            'date_parsed': parse_dt(g.get('date')),
            'venue': g.get('venue'),
            'status_short': (g.get('status') or {}).get('short'),
            'home_id': th.get('id'),
            'home_name': th.get('name'),
            'away_id': ta.get('id'),
            'away_name': ta.get('name'),
            'is_home': is_home,
            'opponent_id': ta.get('id') if is_home else th.get('id'),
            'opponent_name': ta.get('name') if is_home else th.get('name'),
            'team_total': team_total,
            'opp_total': opp_total,
            'result': result,
        })
    games_all.sort(key=lambda x: (x['date_parsed'] is not None, x['date_parsed']), reverse=True)
    selected = games_all[:max(0, int(last_num) if isinstance(last_num, int) else 10)]
    completed = 0
    wins = 0
    losses = 0
    pf = 0
    pa = 0
    home_count = 0
    away_count = 0
    form = []
    for it in selected:
        if it['is_home']:
            home_count += 1
        else:
            away_count += 1
        tt = it.get('team_total')
        ot = it.get('opp_total')
        if isinstance(tt, int) and isinstance(ot, int):
            completed += 1
            pf += tt
            pa += ot
            if it.get('result') == 'W':
                wins += 1
                form.append('W')
            elif it.get('result') == 'L':
                losses += 1
                form.append('L')
            else:
                form.append('D')
        else:
            form.append(None)
    pf_avg = (pf / completed) if completed else None
    pa_avg = (pa / completed) if completed else None
    details = [{k: v for k, v in it.items() if k != 'date_parsed'} for it in selected]
    return {
        'team_id': team_id,
        'team_name': team_name,
        'sample_size': len(selected),
        'completed_count': completed,
        'wins': wins,
        'losses': losses,
        'points_for_total': pf,
        'points_against_total': pa,
        'points_for_avg': pf_avg,
        'points_against_avg': pa_avg,
        'home_count': home_count,
        'away_count': away_count,
        'recent_form': form
    }

@tool
def get_last_num_matches_home(team_id, last_num=10, season='2025-2026', timezone="UTC"):
    """
    获取主场球队最近N场比赛的表现情况。

    Args:
        team_id (int): 主队id。
        last_num (int): 最近N场比赛，默认10场。

    Returns:
        dict: 聚合指标与逐场明细，结构如下：
            - team_id (int), team_name (str)
            - sample_size (int), completed_count (int)
            - wins (int), losses (int)
            - points_for_total (int), points_against_total (int)
            - points_for_avg (float|None), points_against_avg (float|None)
            - home_count (int), away_count (int)
            - recent_form (List[str|None]): 最近N场的W/L/D（按时间倒序）

    Raises:
        RuntimeError: 当找不到数据文件或数据结构异常时抛出。
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    url = f"{BASE_URL}/games"
    headers = {"x-apisports-key": API_KEY}
    if season is None:
        su = f"{BASE_URL}/seasons"
        sh = {"x-apisports-key": API_KEY}
        sr = requests.get(su, headers=sh, timeout=30)
        sr.raise_for_status()
        sd = sr.json()
        sl = sd.get("response") if isinstance(sd, dict) else []
        if isinstance(sl, list) and sl:
            season = sl[-1]
    params = {"team": team_id, "timezone": timezone}
    if season:
        params["season"] = season
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get('response') if isinstance(data, dict) else []
    def to_int(v):
        try:
            return int(v)
        except Exception:
            return None
    def parse_dt(s):
        if isinstance(s, str):
            try:
                s2 = s.replace('Z', '+00:00')
                return datetime.fromisoformat(s2)
            except Exception:
                return None
        return None
    games_all = []
    team_name = None
    for g in resp or []:
        teams = g.get('teams') or {}
        th = teams.get('home') or {}
        ta = teams.get('away') or {}
        if th.get('id') != team_id and ta.get('id') != team_id:
            continue
        if th.get('id') == team_id:
            team_name = team_name or th.get('name')
        elif ta.get('id') == team_id:
            team_name = team_name or ta.get('name')
        scores = g.get('scores') or {}
        sh = scores.get('home') or {}
        sa = scores.get('away') or {}
        ht = to_int(sh.get('total'))
        at = to_int(sa.get('total'))
        is_home = (th.get('id') == team_id)
        team_total = ht if is_home else at
        opp_total = at if is_home else ht
        result = None
        if isinstance(team_total, int) and isinstance(opp_total, int):
            if team_total > opp_total:
                result = 'W'
            elif team_total < opp_total:
                result = 'L'
            else:
                result = 'D'
        games_all.append({
            'game_id': g.get('id'),
            'date': g.get('date'),
            'date_parsed': parse_dt(g.get('date')),
            'venue': g.get('venue'),
            'status_short': (g.get('status') or {}).get('short'),
            'home_id': th.get('id'),
            'home_name': th.get('name'),
            'away_id': ta.get('id'),
            'away_name': ta.get('name'),
            'is_home': is_home,
            'opponent_id': ta.get('id') if is_home else th.get('id'),
            'opponent_name': ta.get('name') if is_home else th.get('name'),
            'team_total': team_total,
            'opp_total': opp_total,
            'result': result,
        })
    games_all.sort(key=lambda x: (x['date_parsed'] is not None, x['date_parsed']), reverse=True)
    selected = games_all[:max(0, int(last_num) if isinstance(last_num, int) else 10)]
    completed = 0
    wins = 0
    losses = 0
    pf = 0
    pa = 0
    home_count = 0
    away_count = 0
    form = []
    for it in selected:
        if it['is_home']:
            home_count += 1
        else:
            away_count += 1
        tt = it.get('team_total')
        ot = it.get('opp_total')
        if isinstance(tt, int) and isinstance(ot, int):
            completed += 1
            pf += tt
            pa += ot
            if it.get('result') == 'W':
                wins += 1
                form.append('W')
            elif it.get('result') == 'L':
                losses += 1
                form.append('L')
            else:
                form.append('D')
        else:
            form.append(None)
    pf_avg = (pf / completed) if completed else None
    pa_avg = (pa / completed) if completed else None
    details = [{k: v for k, v in it.items() if k != 'date_parsed'} for it in selected]
    return {
        'team_id': team_id,
        'team_name': team_name,
        'sample_size': len(selected),
        'completed_count': completed,
        'wins': wins,
        'losses': losses,
        'points_for_total': pf,
        'points_against_total': pa,
        'points_for_avg': pf_avg,
        'points_against_avg': pa_avg,
        'home_count': home_count,
        'away_count': away_count,
        'recent_form': form
    }

@tool
def get_h2h(home_id, away_id, season=None, timezone="UTC"):
    """
    通过主队id、客队id获取双方历史交手（H2H）比赛信息，并输出适合建模分析的聚合与明细。

    Args:
        home_id (int): 主队（分析视角中的“主”方）球队id。
        away_id (int): 客队（分析视角中的“客”方）球队id。
        season (str): 赛季，例如 "2024-2025"，"2025-2026", 可选；不传则返回所有赛季的交手。
        timezone (str): 时区，默认 "UTC"。

    Returns:
        dict: ：
            - season (str): 赛季。
            - home_id (int), home_name (str): 主队id与名称。
            - away_id (int), away_name (str): 客队id与名称。
            - games_count (int): 返回的总比赛数量。
            - completed_games_count (int): 完赛的比赛数量（有总分）。
            - home_wins (int): 主队获胜场次。
            - away_wins (int): 客队获胜场次。
            - home_points_total (int): 主队累计总得分（按每场主队/客队位置统一归集）。
            - away_points_total (int): 客队累计总得分。
            - home_points_avg (float|None): 主队场均得分（仅完赛样本）。
            - away_points_avg (float|None): 客队场均得分（仅完赛样本）。

    Raises:
        RuntimeError: 缺少 API key、参数不完整或 API 返回错误时抛出。
    """
    if not API_KEY:
        raise RuntimeError("API_FOOTBALL_KEY missing")
    if not home_id or not away_id:
        raise RuntimeError("home_id and away_id are required")
    url = f"{BASE_URL}/games"
    headers = {"x-apisports-key": API_KEY}
    params = {"h2h": f"{home_id}-{away_id}", "timezone": timezone}
    if season:
        params["season"] = season
    r = requests.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(str(data.get("errors")))
    resp = data.get("response") if isinstance(data, dict) else []
    games = []
    completed = 0
    home_points_total = 0
    away_points_total = 0
    home_wins = 0
    away_wins = 0
    home_name = None
    away_name = None
    for g in resp or []:
        teams = g.get("teams") or {}
        th = teams.get("home") or {}
        ta = teams.get("away") or {}
        if th.get("id") == home_id:
            home_name = home_name or th.get("name")
        elif ta.get("id") == home_id:
            home_name = home_name or ta.get("name")
        if th.get("id") == away_id:
            away_name = away_name or th.get("name")
        elif ta.get("id") == away_id:
            away_name = away_name or ta.get("name")
        scores = g.get("scores") or {}
        sh = scores.get("home") or {}
        sa = scores.get("away") or {}
        ht = sh.get("total")
        at = sa.get("total")
        winner_team_id = None
        if isinstance(ht, int) and isinstance(at, int):
            completed += 1
            if th.get("id") == home_id:
                home_points_total += ht
            elif ta.get("id") == home_id:
                home_points_total += at
            if ta.get("id") == away_id:
                away_points_total += at
            elif th.get("id") == away_id:
                away_points_total += ht
            if ht > at:
                winner_team_id = th.get("id")
            elif at > ht:
                winner_team_id = ta.get("id")
            if winner_team_id == home_id:
                home_wins += 1
            elif winner_team_id == away_id:
                away_wins += 1
        games.append({
            "game_id": g.get("id"),
            "date": g.get("date"),
            "venue": g.get("venue"),
            "status_short": (g.get("status") or {}).get("short"),
            "home_id": th.get("id"),
            "home_name": th.get("name"),
            "away_id": ta.get("id"),
            "away_name": ta.get("name"),
            "home_total": ht,
            "away_total": at,
            "winner_team_id": winner_team_id,
        })
    home_avg = (home_points_total / completed) if completed else None
    away_avg = (away_points_total / completed) if completed else None
    return {
        "season": season,
        "home_id": home_id,
        "home_name": home_name,
        "away_id": away_id,
        "away_name": away_name,
        "games_count": len(resp or []),
        "completed_games_count": completed,
        "home_wins": home_wins,
        "away_wins": away_wins,
        "home_points_total": home_points_total,
        "away_points_total": away_points_total,
        "home_points_avg": home_avg,
        "away_points_avg": away_avg,
    }

@tool
def get_standing_away(league_id=12, season=None, team_id=None):
    """
    通过联赛id、赛季和客队id获取该球队在该赛季的 standing 信息。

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

@tool
def get_standing_home(league_id=12, season=None, team_id=None):
    """
    通过联赛id、赛季和主队id获取该球队在该赛季的 standing 信息。

    Args:
        league_id (int): 联赛id，默认 12（NBA）。
        season (str): 赛季，例如 "2025-2026"。必填。
        team_id (int): 主队id。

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
