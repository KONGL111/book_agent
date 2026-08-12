import json

import asyncio
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

# 将项目根目录加入 sys.path，保证 import agent.memory 可用
import sys

from agent.models import UsageSummary

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.memory import FileStore, SessionRecord

SESSION_FILE_STORE = FileStore()  # 默认存 .port_sessions/


def _serialize_messages(messages) -> tuple[str, ...]:
    """把消息序列化为带角色的 JSON，保存时保留角色信息"""
    return tuple(
        json.dumps({"role": getattr(m, "type", "unknown"), "content": str(m.content)}, ensure_ascii=False)
        for m in messages
    )


def _deserialize_messages(raw_messages: tuple[str, ...]) -> list:
    """把文件里的历史消息反序列化为 LangChain 消息，作为对话上下文喂回 agent"""
    history = []
    for raw in raw_messages:
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue  # 旧格式（纯文本）跳过
        role = data.get("role")
        content = data.get("content", "")
        if role == "human":
            history.append(HumanMessage(content=content))
        elif role == "ai":
            history.append(AIMessage(content=content))
        # 工具调用消息不恢复，模型只需要对话内容
    return history


async def run_chat_loop() -> None:
    """启动 MCP-Agent 聊天循环"""

    with open("servers_config.json", "r", encoding="utf-8") as fp:
        servers_cfg = json.load(fp)
    # 1. 连接多台 MCP 服务器
    mcp_client = MultiServerMCPClient(servers_cfg)
    tools = await mcp_client.get_tools()

    # 2. 初始化大模型
    model = ChatOpenAI(
    model="auto",
    base_url="http://localhost:3001/v1",
    api_key="freellmapi-e30285123acc6ee9a186c0b1e465ef7e7afc976efdf584bb",
    temperature=0.2
)
    path = r"D:\图书通用agent\bookmanageagent\agent\prompts\agent_react.txt"
    with open(path, 'r', encoding="utf-8") as f:
        system_prompt=f.read()
    # 3. 构造 Agent（带记忆）
    checkpointer = MemorySaver()
    # tools = client.get_tools()  从MCP客户端获取工具列表不变
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=checkpointer,  # 开启自动对话记忆
        debug=False
    )
    # 4. CLI 聊天循环
    loaded_ids: set[str] = set()  # 记录本进程已激活的对话id，避免重复加载历史
    while True:
        com_id=input("\n请输入对话id").strip()
        user_input = input("\n请输入问题: ").strip()
        if user_input.lower() == "quit":
            break

        # 首次遇到该对话id时，从文件恢复历史（消息 + token）
        if com_id not in loaded_ids:
            loaded_ids.add(com_id)
            prev = await SESSION_FILE_STORE.load(com_id)
            history_messages = _deserialize_messages(prev.messages) if prev else []
            com = UsageSummary(
                input_tokens=prev.input_tokens if prev else 0,
                output_tokens=prev.output_tokens if prev else 0,
            )
        else:
            history_messages = []

        result = await agent.ainvoke(
            {"messages": history_messages + [HumanMessage(content=user_input)]},
            config={"configurable": {"thread_id": f"{com_id}"}}  # 对话ID
        )
        com = com.add_turn(prompt=user_input, output=result['messages'][-1].content)
        print(f"\nAI: {result['messages'][-1].content}")

        # 5. 每轮对话结束后持久化到文件（重启后仍可恢复）
        await SESSION_FILE_STORE.save(SessionRecord(
            session_id=com_id,                                    # 与 thread_id 对应
            messages=_serialize_messages(result["messages"]),
            input_tokens=com.input_tokens,
            output_tokens=com.output_tokens,
        ))

    # 6. 清理
    await mcp_client.cleanup()
if __name__ == "__main__":
    # 异步程序标准启动方式
    asyncio.run(run_chat_loop())