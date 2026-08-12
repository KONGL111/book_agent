# select_book.py
from mcp.server import Server
from mcp.types import Tool, TextContent
import pymysql
import sys
import json
import asyncio

# 1. 初始化服务
app = Server("select-book-server")

# 存储工具处理函数映射
tool_handlers = {}


# 2. 【固定写法】声明所有可用工具的元数据
@app.list_tools()
async def list_available_tools() -> list[Tool]:
    return [
        Tool(
            name="select_book",
            description="根据书名将书本的所有数据从数据库中查询出来",
            inputSchema={
                "type": "object",
                "properties": {
                    "bookname": {
                        "type": "string",
                        "description": "需要查询的图书名称"
                    }
                },
                "required": ["bookname"]
            }
        )
    ]


# 3. 实现删除图书核心逻辑
async def select_book_handler(bookname: str):
    db = None
    cursor = None
    try:
        db = pymysql.connect(
            host="127.0.0.1",
            port=3306,
            user="root",
            password="123456",
            database="tushu",
            charset="utf8mb4"
        )
        cursor = db.cursor()
        sql = "select name, author, publish,stock,category from book where name=%s"
        affect_rows = cursor.execute(sql, (bookname,))
        row = cursor.fetchone()

        if affect_rows > 0:
            res = {"code": 0, "msg": f"成功查询{affect_rows}条，书名：{bookname}，作者：{row[1]}，出版社：{row[2]}，库存：{row[3]}，分类：{row[4]}"}
        else:
            res = {"code": 1, "msg": f"未找到书籍【{bookname}】"}
    except Exception as e:
        res = {"code": -1, "msg": f"查找失败：{str(e)}"}
    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()
    return json.dumps(res, ensure_ascii=False)


# 注册处理器映射
tool_handlers["select_book"] = select_book_handler


# 4. 【固定写法】统一接收工具调用并分发执行
@app.call_tool()
async def dispatch_tool_call(name: str, arguments: dict):
    if name not in tool_handlers:
        raise ValueError(f"工具 {name} 不存在")

    # 执行对应函数
    result_str = await tool_handlers[name](**arguments)
    # 返回MCP标准格式
    return [TextContent(type="text", text=result_str)]


# 5. 旧版MCP标准启动入口
async def main():
    from mcp.server.stdio import stdio_server
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())