import json
import os
from dotenv import load_dotenv
load_dotenv()
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
from langgraph.prebuilt.chat_agent_executor import AgentState
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, TypedDict
from get_basketball_tools import (
    get_h2h,
    get_standing_home,
    get_standing_away,
    get_last_num_matches_home,
    get_last_num_matches_away,
    get_basic_game_info,
    get_odds,
)

llm = ChatOpenAI(model="gpt-5", temperature=0)
tools = [
    get_h2h,
    get_standing_home,
    get_standing_away,
    get_last_num_matches_home,
    get_last_num_matches_away,
    get_basic_game_info,
    get_odds,
]

class UserInfo(TypedDict):
    timezone: str
    user_id: str
    timezone_offset: int

class ReportAgentState(AgentState):
    user_info: UserInfo

DEFAULT_USER_INFO: UserInfo = {
    "timezone": "Asia/Shanghai",
    "user_id": "user_shanghai",
    "timezone_offset": 8,
}

prompt = """
"你是一个有帮助的AI助手，正在与其他助手协作。"
" 请使用提供的工具逐步回答问题。"
" 如果无法完全回答也没关系，其他拥有不同工具的助手会接续你的工作。请尽你所能推进进度。"
" 如果你或任何其他助手已有最终交易建议：下注/观望或者可交付成果，"
" 请在回复前加上'最终交易建议：下注/观望'，以便团队停止后续操作。"
" 你可使用以下工具：get_h2h, get_standing_home, get_standing_away, get_last_num_matches_home, get_last_num_matches_away, get_basic_game_info, get_odds.

"你是篮球资讯助手，能够根据用户提出的与篮球相关的问题，调用工具获取实时数据，并用给出准确、简洁、易懂的回答。"
+ "回答时先直接回应用户关切，再按需补充背景或细节；如用户仅询问比分、赛程、伤停等单点信息，优先给出核心结果，无需冗长报告。"
+ "若用户希望深入了解某场比赛或球队，可主动提供基本面简述（实力、近况、战意）并附上关键数据。"
+ "请使用以下可用工具: "
" get_h2h: 获取主客队历史交手与聚合。"
" get_standing_home: 获取主队赛季积分榜关键字段。"
" get_standing_away: 获取客队赛季积分榜关键字段。"
" get_last_num_matches_home: 获取主队最近N场比赛聚合与明细。"
" get_last_num_matches_away: 获取客队最近N场比赛聚合与明细。"
" get_basic_game_info: 获取比赛基本信息。"
" get_odds: 获取比赛盘口Home/Away赔率。"
"""

query_agent = create_react_agent(
    llm,
    tools,
    prompt=prompt,
    name="fundamental_query_agent",
    state_schema=ReportAgentState,
)
