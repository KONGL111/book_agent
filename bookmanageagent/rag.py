from os import name
from pathlib import Path
import re
import jieba
import pickle
import numpy as np
import pymysql
from sklearn.metrics.pairwise import cosine_similarity
import ollama
import chromadb

client=chromadb.PersistentClient(path=r"D:\图书通用agent\chroma_db")
coll = client.get_or_create_collection(name="rag")
class book:
    def __init__(self,id:int,bookname:str,user:str,publish:str,stock:int):
        self.id=id
        self.bookname=bookname
        self.user=user
        self.publish=publish
        self.stock=stock
class RagSystem:
    def __init__(self, api_key: str, docs_path: str = 'docs'):
        self.api_key = api_key
        self.docs_path = Path(docs_path)
        self.documents = []
        self.chunks_content = []
        self.sql_chunks_content=[]
        self.vectorizer = None
        self.doc_vectors = []
        self.cache_dir = Path("cache")
        self.cache_dir.mkdir(exist_ok=True)
        self.chunks_cache = self.cache_dir / "doc_chuck_cache.pkl"
        self.vector_cache = self.cache_dir / "doc_vector_cache.pkl"
        

    def load_documents(self):
        print("正在加载文档")
        for file in self.docs_path.glob("*.txt"):
            print(file)
            with open(file, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    # 将 path 转换为字符串
                    self.documents.append({"filename": file.name, "content": content, "path": str(file)})
        print(f"共加载{len(self.documents)}个文档")

    def preprocess(self, text: str, text_size: int = 50):
        content = re.split(r'[。！？]', text)
        content = [s.strip() for s in content if s.strip()]
        chunks = []
        chunk = ""
        for c in content:
            if len(chunk) + len(c) <= text_size:
                chunk += c + '。'
            else:
                chunks.append(chunk)
                chunk = ""
                chunk += c + '。'
        if chunk:
            chunks.append(chunk)
        return chunks

    def process_documents(self):
        """对文档进行预处理分块"""
        for doc in self.documents:
            chunks = self.preprocess(doc["content"])
            for i, chunk in enumerate(chunks):
                self.chunks_content.append(
                    {"source": doc["filename"], "content": chunk, "chunk_id": i, "chunk_path": doc["path"]})
        with open(self.chunks_cache, "wb") as f:
            pickle.dump(self.chunks_content, f)
        for i in self.chunks_content:
            print(i)
    def sql_process_documents(self):
        """对数据库返回的文档进行预处理分块"""
        # 1. 建立数据库连接
        db = pymysql.connect(
            host="127.0.0.1",  # 数据库地址
            port=3306,  # 端口
            user="root",  # 账号
            password="123456",  # 密码
            database="tushu",  # 数据库名
            charset="utf8mb4"
        )
        cursor = db.cursor()
        sql = "SELECT id, name, author,publish,stock FROM book LIMIT 10;"
        cursor.execute(sql)
        all_data = cursor.fetchall()
        for i in all_data:
            chunk= {
                "id":i[0],
                "name":i[1],
                "author":i[2],
                "publish":i[3],
                "stock":i[4]
            }
            self.sql_chunks_content.append(chunk)
        return self.sql_chunks_content
    def emb(self,text: str):
        return ollama.embeddings(model="bge-m3:latest", prompt=text)["embedding"]

    def build_vector_index(self):
        """构建向量索引"""
        print("加载嵌入模型...")
        if coll.count() > 0:
            print("向量索引已存在，无需重新构建")
            return
        text = [chunk for chunk in self.chunks_content]
        for idx,i in enumerate(text):
            if not i["content"]:
                continue
            try:
                response = self.emb(i["content"])
                # 检查返回类型
                coll.add(
                    ids=[f"chunk_{idx}"],
                    documents=[i["content"]],
                    embeddings=[response],
                    metadatas=[{"source": i["source"], "chunk_id": i["chunk_id"], "chunk_path": i["chunk_path"]}],
                )
            except Exception as e:
                print(f"生成嵌入失败: {e}")

    def sql_build_vector_index(self):
        """构建向量索引"""
        # 如果没有从数据库读到数据，直接退出
        if len(self.sql_chunks_content) == 0:
            print("请先执行 sql_process_documents() 读取MySQL数据")
            return

        for idx, item in enumerate(self.sql_chunks_content):
            # item 就是单本图书字典：id/name/author/publish/stock
            # 1. 把结构化数据库字段拼接成一段自然语言文本（必须做，向量只能理解文本）
            book_text = f"图书ID：{item['id']}，书名：{item['name']}，作者：{item['author']}，出版社：{item['publish']}，库存：{item['stock']}本"

            try:
                # 2. 文本向量化（调用ollama bge-m3）
                vec = self.emb(book_text)

                # 3. 插入Chroma向量库
                coll.add(
                    # 唯一ID，加sql前缀区分文本文件数据
                    ids=[f"sql_book_{idx}"],
                    # 原始文本，召回后给大模型
                    documents=[book_text],
                    # 向量数组
                    embeddings=[vec],
                    # 元数据：存数据库主键，方便后续溯源
                    metadatas=[
                        {
                            "type": "mysql_book",
                            "book_id": item["id"],
                            "book_name": item["name"]
                        }
                    ]
                )
                print(f"已入库第{idx}本：{item['name']}")
            except Exception as e:
                print(f"入库失败：{e}")

    def search(self, query: str, top_k: int = 5, similarity_threshold: float = 0.1):
        """搜索相关文档"""
        if coll.count() == 0:
            print("请先初始化向量索引")
            return None
        
        try:
            results = coll.query(
                query_embeddings=[self.emb(query)],
                n_results=top_k,
                include=["documents","embeddings","metadatas"],
            )
            print(results)
            return results
        except Exception as e:
            print(f"搜索失败: {e}")
            return []

    def ask(self, query: str):
        """回答用户查询"""
        results = self.search(query)
        if not results:
            return {
                "question": query,
                "answer": "未找到相关文档",
                "source": []
            }
        else:
            return {
                "question": query,
                "answer": f"找到{len(results)}个相关文档",
                "source": results
            }


def main():
    while True:
        query = input("请输入查询内容：")
        if not query:
            continue
        result = rag.ask(query)
        print(result)


if __name__ == "__main__":
    rag = RagSystem(api_key="your_api_key", docs_path="docs")
    print(rag.sql_process_documents())
    rag.sql_build_vector_index()
    main()
