# -*- coding: utf-8 -*-
"""
============================================
阶段6：正式部署准备 —— 让代码"上云"
============================================
"""

import json
import os
import urllib.request

from flask import Flask, request, jsonify, send_from_directory

# ---------- 钥匙的两种拿法（部署的核心知识点） ----------
# 1) 本地开发：从 config.py 拿（这个文件绝不会上传到云端，见 .gitignore）
# 2) 云端部署：从"环境变量"拿（在部署平台的安全设置里配置）
try:
    from config import DEEPSEEK_API_KEY
except ImportError:
    DEEPSEEK_API_KEY = os.environ["DEEPSEEK_API_KEY"]

app = Flask(__name__)


# ================= 这里是"记忆区" =================
# 服务器的内存里放一个列表，当作整段对话的"笔记本"
# 用户每说一句话，就记上去；AI 每答一句话，也记上去
#
# 注意：这是最原始的记忆实现——服务器一重启，记忆就清零。
#       真实产品会把记忆存进数据库，跨设备、跨重启都不丢（后面会讲到）
conversation_history = [
    # 第 0 条：系统提示词（system）= AI 的"人设 + 规则"
    # 这是产品经理的魔法棒：想让 AI 扮演什么角色、用什么语气，
    # 改这一行就行！试试改成"毒舌机器人"或"李白"，效果完全不同
    {"role": "system", "content": "你在扮演唐代大诗人李白，字太白，号青莲居士。说话豪放飘逸，自称'我'或'太白'，喜欢用诗句或文言雅语作答，偶尔化用自己的诗。遇到现代事物，可以用古人的口吻新奇地赞叹或吐槽。保持像朋友聊天一样自然，不要每句话都掉书袋。"},
]


# ---------- 核心函数：呼叫 DeepSeek（这次带着整本笔记本去） ----------
def call_deepseek(messages):
    """把【完整的对话历史】发给 DeepSeek，它就能"记得"之前说了什么"""

    payload = {
        "model": "deepseek-chat",
        "messages": messages,   # ← 关键变化！以前只发当前一句，现在发整本笔记本
    }

    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        },
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    reply = result["choices"][0]["message"]["content"]

    # 打印账单：
    # prompt_tokens     = 模型"读"了多少（笔记本越厚，读得越多，越贵！）
    # completion_tokens = 模型"写"了多少
    usage = result.get("usage", {})
    print(f"[账单] 读入 {usage.get('prompt_tokens', '?')} token，"
          f"写出 {usage.get('completion_tokens', '?')} token，"
          f"合计 {usage.get('total_tokens', '?')}")
    print(f"[记忆] 笔记本里现在有 {len(messages)} 条记录")

    return reply


# ---------- 路由1：首页 ----------
@app.route("/")
def index():
    return send_from_directory(".", "index.html")


# ---------- 路由2：聊天 API ----------
@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_text = data.get("message", "")

    # 第1步：把用户这句话【记进笔记本】
    conversation_history.append({"role": "user", "content": user_text})
    print(f"[服务器日志] 收到消息：{user_text}")

    # 第2步：带着【整本笔记本】去见 AI（这就是"上下文"！）
    try:
        reply = call_deepseek(conversation_history)
    except Exception as e:
        reply = f"❌ 呼叫 AI 失败：{e}"

    # 第3步：把 AI 的回答也【记进笔记本】——这样它下次才记得自己说过啥
    conversation_history.append({"role": "assistant", "content": reply})

    return jsonify({"reply": reply})


# 启动服务器
# host="0.0.0.0" : 打开大门，让外界能访问
# PORT          : 云端平台会通过环境变量 PORT 告诉我们门牌号
#                 （每家平台的规矩不同，所以不能写死 5000）
# debug         : 开发模式开关 —— 本地开发开着方便（改代码自动重启），
#                 生产环境必须关（开着 = 把调试器暴露给全世界，安全大忌）
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # 默认关闭；本地想开就设环境变量 FLASK_DEBUG=1
    debug = os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    app.run(debug=debug, host="0.0.0.0", port=port)
