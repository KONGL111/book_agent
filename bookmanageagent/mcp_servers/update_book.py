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
            name="update_book",
            description="修改图书信息到tushu数据库book表",
            inputSchema={
    "type": "object",
    "properties": {
        "bookname": {
            "type": "string",
            "description": "图书名称（必填，用于定位要修改的图书，书名本身不可修改）"
        },
        "author": {
            "type": "string",
            "description": "图书作者（可选，不传则保持原值）"
        },
        "publish": {
            "type": "string",
            "description": "出版社（可选，不传则保持原值）"
        },
        "stock": {
            "type": "integer",
            "description": "图书库存数量（可选，不传则保持原值）"
        },
        "category": {
            "type": "string",
            "description": "图书分类（可选，不传则保持原值）"
        }
    },
    "required": ["bookname"]
}
        )
    ]

# 2. 修改图书业务逻辑
async def update_book_handler(bookname: str, author: str = None, publish: str = None, stock: int = None, category: str = None):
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

        # 动态构建 SET 子句，只更新传入的字段；书名不可改
        field_map = {
            "author": ("author", author),
            "publish": ("publish", publish),
            "stock": ("stock", stock),
            "category": ("category", category),
        }
        set_clauses = []
        params = []
        updated_fields = {"bookname": bookname}
        for key, (col, val) in field_map.items():
            if val is not None:
                set_clauses.append(f"{col}=%s")
                params.append(val)
                updated_fields[key] = val

        if not set_clauses:
            return json.dumps({"code": 1, "msg": "未传入需要修改的字段，书名不可修改"}, ensure_ascii=False)

        params.append(bookname)
        sql = f"UPDATE book SET {', '.join(set_clauses)} WHERE name=%s"
        affect_rows = cursor.execute(sql, tuple(params))
        db.commit()

        if affect_rows > 0:
            res = {
                "code": 0,
                "msg": f"图书《{bookname}》修改成功",
                "data": updated_fields
            }
        else:
            res = {"code": 1, "msg": f"未找到图书《{bookname}》，修改未生效"}

    except Exception as e:
        if db:
            db.rollback()
        res = {"code": -1, "msg": f"修改失败：{str(e)}"}
    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()

    return json.dumps(res, ensure_ascii=False)

# 绑定工具名和处理函数
tool_handlers["update_book"] = update_book_handler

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
