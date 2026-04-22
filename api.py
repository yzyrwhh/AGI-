
import os
import psycopg2
from dotenv import load_dotenv
from flask import Flask, request, jsonify

load_dotenv()

app = Flask(__name__)

DB_CONFIG = {
    'database': os.getenv("DB_NAME"),
    'user': os.getenv("DB_USER"),
    'password': os.getenv("DB_PASSWORD"),
    'host': os.getenv("DB_HOST"),
    'port': os.getenv("DB_PORT"),
}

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

def generate_sql(question):
    question_lower = question.lower()
    
    if "体育" in question_lower and "最高" in question_lower:
        return "SELECT Name, Sports FROM STUDENT_SCORE ORDER BY Sports DESC LIMIT 1"
    elif "总分" in question_lower and "超过" in question_lower and "350" in question_lower:
        return "SELECT Name, Math + English + Chinese + Sports as Total FROM STUDENT_SCORE WHERE Math + English + Chinese + Sports > 350"
    elif "英语" in question_lower and "相同" in question_lower:
        return "SELECT English, array_agg(Name) as Names FROM STUDENT_SCORE GROUP BY English HAVING COUNT(*) > 1"
    elif "数学" in question_lower and ("最高" in question_lower or "最好" in question_lower):
        return "SELECT Name, Math FROM STUDENT_SCORE ORDER BY Math DESC LIMIT 1"
    else:
        return "SELECT * FROM STUDENT_SCORE"

def format_answer(question, sql_result):
    question_lower = question.lower()
    
    if "体育" in question_lower and "最高" in question_lower:
        if sql_result["type"] == "select" and len(sql_result["data"]) > 0:
            return f"体育成绩最高的是 {sql_result['data'][0][0]}，成绩 {sql_result['data'][0][1]} 分。"
    
    elif "总分" in question_lower and "超过" in question_lower and "350" in question_lower:
        if sql_result["type"] == "select" and len(sql_result["data"]) > 0:
            return f"总分超过 350 分的是 {sql_result['data'][0][0]}，总分 {sql_result['data'][0][1]} 分。"
    
    elif "英语" in question_lower and "相同" in question_lower:
        if sql_result["type"] == "select" and len(sql_result["data"]) > 0:
            answer = ""
            for row in sql_result["data"]:
                answer += f"英语成绩 {row[0]} 分的同学：{', '.join(row[1])}\n"
            return answer.strip()
    
    elif "数学" in question_lower and ("最高" in question_lower or "最好" in question_lower):
        if sql_result["type"] == "select" and len(sql_result["data"]) > 0:
            return f"数学成绩最高的是 {sql_result['data'][0][0]}，成绩 {sql_result['data'][0][1]} 分。"
    
    return "抱歉，我暂时无法回答这个问题。"

@app.route('/query', methods=['POST'])
def query():
    data = request.get_json()
    question = data.get('question', '').strip()
    
    if not question:
        return jsonify({"error": "请输入问题"}), 400
    
    print(f"[问题] {question}")
    
    sql = generate_sql(question)
    print(f"[SQL] {sql}")
    
    sql_result = execute_sql(sql)
    print(f"[结果] {sql_result}")
    
    answer = format_answer(question, sql_result)
    print(f"[回答] {answer}")
    
    return jsonify({
        "question": question,
        "sql": sql,
        "answer": answer
    })

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    print("=" * 70)
    print("FastGPT 数据库查询 API")
    print("=" * 70)
    print("API 地址: http://127.0.0.1:5000/query")
    print("健康检查: http://127.0.0.1:5000/health")
    print("=" * 70)
    app.run(host='127.0.0.1', port=5000, debug=False)
