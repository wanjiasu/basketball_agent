import asyncio
import os

from langgraph_sdk import get_client


PROMPT = "请给我一个比赛454815的基本报告"
BASE_URL = os.getenv("LANGGRAPH_URL", "http://127.0.0.1:2024")


async def main() -> None:
    # 使用 LangGraph SDK 直接调用本地 dev server，获取最终输出
    async with get_client(url=BASE_URL) as client:
        state = await client.runs.wait(
            thread_id=None,
            assistant_id="report_agent",
            input={"messages": [{"role": "user", "content": PROMPT}]},
        )

    messages = state.get("messages") if isinstance(state, dict) else None
    if messages:
        last = messages[-1]
        print(last.get("content") or last)
    else:
        print(state)


if __name__ == "__main__":
    asyncio.run(main())
