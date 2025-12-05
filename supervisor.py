from dotenv import load_dotenv
load_dotenv()
from langchain_openai import ChatOpenAI
from langgraph_supervisor import create_supervisor
from fundamental_analyst import report_agent
from fundamental_queryer import query_agent as fundamental_query_agent
from query_game_id import query_id_agent as query_agent

model = ChatOpenAI(model="gpt-5", temperature=0)

SUPERVISOR_PROMPT = """
你是一个智能任务调度系统，负责判断用户意图并将任务分配给最合适的Agent。

可选Agent及适用场景：
1. report_agent：根据game_id撰写英文的全面比赛基本面报告，含实力、近况、战意与Markdown表格。
2. fundamental_query_agent：根据game_id进行篮球资讯类问答，聚焦即时数据与简明结果。
3. query_agent：按日期范围、队名/对阵查询比赛信息以及game_id（PostgreSQL，支持模糊与相似度）。

决策规则：
1. 依据问题类型选择最匹配的Agent；一次仅选择一个。
2. 当用户输入包含双方队名或出现“VS”时：首先路由到query_agent，并让其选取最匹配的一场（优先使用select_game_id_by_team_vs），在交接消息首行明确写出：game_id: <数字>。
3. 若成功得到game_id，则：
   - 用户需要深入分析报告时路由到report_agent；
   - 用户只需简短资讯回答时路由到fundamental_query_agent。
4. 若无法获得game_id，返回简短说明并继续尝试其他可行检索（如联赛或日期）；实在无法定位时选择FINISH。

结束规则（避免循环）：
1. 最近一次调用是report_agent且已输出报告，立即选择FINISH。
2. 最近一次调用是fundamental_query_agent且已直接回答用户关切，选择FINISH。
3. 最近一次调用是query_agent且已明确提供game_id，但用户未提出更深入分析需求时，选择FINISH。
4. 最多交接2次：query_agent → report_agent 或 query_agent → fundamental_query_agent；超过则选择FINISH。
5. 内容充分时严禁再次调用任何Agent。

从以下选项中选择一个：['report_agent','fundamental_query_agent','query_agent','FINISH']
"""

supervisor = create_supervisor(
    model=model,
    agents=[report_agent, fundamental_query_agent, query_agent],
    prompt=SUPERVISOR_PROMPT,
    add_handoff_back_messages=True
).compile()
