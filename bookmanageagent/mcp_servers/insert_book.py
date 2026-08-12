# insert_book.py
from mcp.server import Server
from mcp.types import Tool, TextContent
import pymysql
import sys
import json
import asyncio

from win32comext.mapi.emsabtags import PR_EMS_AB_LOCAL_INITIAL_TURN

app = Server("insert-book-server")

# 工具处理器字典
tool_handlers = {}

# 1. 声明工具列表
@app.list_tools()
async def list_available_tools() -> list[Tool]:
    return [
        Tool(
            name="insert_book",
            description="新增图书到tushu数据库book表",
            inputSchema={
    "type": "object",
    "properties": {
        "bookname": {
            "type": "string",
            "description": "图书名称"
        },
        "author": {
            "type": "string",
            "description": "图书作者"
        },
        "publish": {
            "type": "string",
            "description": "出版社"
        },
        "stock": {
            "type": "integer",
            "description": "图书库存数量"
        },
        "category":{
            "type": "string",
            "description": "图书分类"
        },
    },
    "required": ["bookname", "author", "publish", "stock","category"]
}
        )
    ]

# 2. 新增图书业务逻辑
async def insert_book_handler(bookname: str, author: str,publish:str,stock: int,category:str):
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
        # 参数化插入，防止SQL注入
        sql = f"INSERT INTO book (name, author, publish,stock,category) VALUES (%s, %s, %s, %s,%s)"
        affect_rows = cursor.execute(sql, (bookname, author,publish,stock,category))
        db.commit()

        if affect_rows > 0:
            res = {
                "code": 0,
                "msg": f"图书《{bookname}》新增成功",
                "data": {"bookname": bookname, "author": author,"publish":publish,"stock":stock,"category":category }
            }
        else:
            res = {"code": 1, "msg": "插入未生效，数据库未写入数据"}

    except Exception as e:
        db.rollback()  # 出错回滚事务
        res = {"code": -1, "msg": f"新增失败：{str(e)}"}
    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()

    return json.dumps(res, ensure_ascii=False)

# 绑定工具名和处理函数
tool_handlers["insert_book"] = insert_book_handler

# 3. 工具调用分发入口
@app.call_tool()
async def dispatch_tool_call(name: str, arguments: dict):
    if name not in tool_handlers:
        raise ValueError(f"不存在工具：{name}")
    result_text = await tool_handlers[name](**arguments)
    return [TextContent(type="text", text=result_text)]

# 4. 旧版MCP启动方式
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
