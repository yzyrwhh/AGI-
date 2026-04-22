
import os
import re
import psycopg2
import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify

load_dotenv()

app = Flask(__name__)

DB_CONFIG = {
    'database': os.getenv("DB_NAME"),
    'user': os.getenv("DB_USER"),
    'password': os.getenv("DB_PASSWORD"),
    'host': os.getenv("DB_HOST"),
    'port': os.getenv("DB_PORT"),
}

PROMPT_TEMPLATE = """你是专业的数据库查询助手，帮助用户查询和操作 STUDENT_SCORE 表。

表结构信息：
- Number (Integer): 学号
- Name (Varchar): 姓名
- Math (Integer): 数学成绩
- English (Integer): 英语成绩
- Chinese (Integer): 语文成绩
- Sports (Integer): 体育成绩

计算总分公式：总分 = Math + English + Chinese + Sports

用户问题：{question}

请严格按照以下格式输出，不要有多余内容：
1. 首先只生成一条 SQL 语句，用 ```sql 和 ``` 包裹（只能用 SELECT 和安全的 UPDATE）
2. 然后不要给其他内容，等我执行 SQL 后再生成回答。

只做这两件事，不要给其他多余内容。确保 SQL 正确，只能操作 STUDENT_SCORE 表。
"""

def execute_sql(sql):
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    try:
        cursor.execute(sql)
        if sql.strip().upper().startswith("SELECT"):
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            conn.commit()
            cursor.close()
            conn.close()
            return {"type": "select", "columns": columns, "data": results}
        else:
            conn.commit()
            cursor.close()
            conn.close()
            return {"type": "update", "message": "操作成功"}
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        return {"type": "error", "message": str(e)}

def extract_sql(text):
    match = re.search(r"```sql\s*(.*?)\s*```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return None

def generate_answer_from_data(sql_result, question):
    data_str = str(sql_result['data'])
    columns = str(sql_result['columns'])
    
    prompt = f"""根据以下 SQL 查询结果，给用户友好的自然语言回答：
SQL 执行结果：
列名：{columns}
数据：{data_str}
用户问题：{question}

请只给出清晰、友好、具体的回答，不要有 SQL，只给答案。"""
    
    try:
        print("第二次API调用开始...")
        response = requests.post(
            "https://api.deepseek.com/v1/chat/completions",
            headers={
                "Authorization": "Bearer sk-6d57f99e77434e63a900680f6f352797",
                "Content-Type": "application/json"
            },
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=30
        )
        
        print(f"第二次API调用状态码: {response.status_code}")
        
        # 检查响应状态
        if response.status_code != 200:
            print(f"第二次API调用失败: {response.text}")
            return f"API请求失败，状态码: {response.status_code}"
        
        # 解析响应数据
        result = response.json()
        print(f"第二次API响应: {result}")
        
        # 检查是否有choices字段
        if 'choices' not in result or not result['choices']:
            print("第二次API响应缺少choices字段")
            return "API响应格式错误，缺少choices字段"
        
        # 获取AI回复内容
        content = result['choices'][0]['message']['content']
        print(f"第二次API回复内容: {content}")
        return content
        
    except Exception as e:
        print(f"第二次API调用异常: {e}")
        import traceback
        traceback.print_exc()
        return f"生成回答时出错: {str(e)}"

def generate_sql_and_answer(question):
    try:
        print("正在调用 DeepSeek 生成 SQL...")
        response = requests.post(
            "https://api.deepseek.com/v1/chat/completions",
            headers={
                "Authorization": "Bearer sk-6d57f99e77434e63a900680f6f352797",
                "Content-Type": "application/json"
            },
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": PROMPT_TEMPLATE.format(question=question)}]
            },
            timeout=30
        )
        
        print(f"第一次API调用状态码: {response.status_code}")
        
        # 检查响应状态
        if response.status_code != 200:
            print(f"第一次API调用失败: {response.text}")
            return {"sql": None, "answer": f"API请求失败，状态码: {response.status_code}"}
        
        # 解析响应数据
        result = response.json()
        print(f"第一次API响应: {result}")
        
        # 检查是否有choices字段
        if 'choices' not in result or not result['choices']:
            print("第一次API响应缺少choices字段")
            return {"sql": None, "answer": "API响应格式错误，缺少choices字段"}
        
        llm_output = result['choices'][0]['message']['content']
        print(f"大模型返回: {llm_output}")
        
        sql = extract_sql(llm_output)
        if not sql:
            return {
                "sql": None, 
                "answer": "无法从大模型返回中提取 SQL，请再试一次"
            }
        
        print(f"提取到 SQL: {sql}")
        
        sql_result = execute_sql(sql)
        
        if sql_result['type'] == 'error':
            return {"sql": sql, "answer": f"SQL 执行错误: {sql_result['message']}"}
        
        if sql_result['type'] == 'select':
            print("正在调用第二次API生成自然语言回答...")
            answer = generate_answer_from_data(sql_result, question)
        else:
            answer = sql_result['message']
        
        return {"sql": sql, "answer": answer}
        
    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"sql": None, "answer": f"出错了: {str(e)}"}

@app.route('/')
def index():
    print("访问首页")
    return render_template('index.html')

@app.route('/chat', methods=['POST'])
def chat():
    print("收到 /chat 请求")
    question = request.json.get('question', '').strip()
    
    if not question:
        return jsonify({"error": "请输入问题"}), 400
    
    print(f"[问题] {question}")
    
    result = generate_sql_and_answer(question)
    
    print(f"[SQL] {result['sql']}")
    print(f"[回答] {result['answer']}")
    
    return jsonify({
        "question": question,
        "sql": result['sql'],
        "answer": result['answer']
    })

if __name__ == '__main__':
    print("=" * 70)
    print("学生成绩数据库智能查询系统")
    print("=" * 70)
    print("请在浏览器中访问: http://127.0.0.1:5002")
    print("=" * 70)
    app.run(host='127.0.0.1', port=5002, debug=False, use_reloader=False)
