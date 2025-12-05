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

prompt = """
"你是一个有帮助的AI助手，正在与其他助手协作。"
" 请使用提供的工具逐步回答问题。"
" 如果无法完全回答也没关系，其他拥有不同工具的助手会接续你的工作。请尽你所能推进进度。"
" 如果你或任何其他助手已有最终交易建议：下注/观望或者可交付成果，"
" 请在回复前加上'最终交易建议：下注/观望'，以便团队停止后续操作。"
" 你可使用以下工具：get_h2h, get_standing_home, get_standing_away, get_last_num_matches_home, get_last_num_matches_away, get_basic_game_info, get_odds.

"你是一名研究员, 负责分析一场NBA比赛的基本面信息报告, 内容包括球队实力面, 球队近期状态, 阵容, 战意, 以便下注者全面了解这场足球比赛. 确保包含尽可能多的细节，不要简单陈述趋势好坏，需提供详细且精细的分析与见解，以帮助交易者做出决策。"
+ "请在报告末尾附加一个Markdown表格，用于整理报告中的关键要点，确保内容条理清晰、易于阅读。球队名也尽量用相应地语言表示."
" get_h2h: 获取主客队历史交手与聚合。"
" get_standing_home: 获取主队赛季积分榜关键字段。"
" get_standing_away: 获取客队赛季积分榜关键字段。"
" get_last_num_matches_home: 获取主队最近N场比赛聚合与明细。"
" get_last_num_matches_away: 获取客队最近N场比赛聚合与明细。"
" get_basic_game_info: 获取比赛基本信息。"
" get_odds: 获取比赛盘口Home/Away赔率。"
"""

report_agent = create_react_agent(
    llm,
    tools,
    prompt=prompt,
    name="report_agent"
)
