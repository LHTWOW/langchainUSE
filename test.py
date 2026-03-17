import os
from dotenv import load_dotenv
from openai import OpenAI

# 加载 .env 文件中的环境变量
load_dotenv()

# 从环境变量读取配置
api_key = os.getenv("DOUBAO_API_KEY")
base_url = os.getenv("DOUBAO_BASE_URL")
model = os.getenv("DOUBAO_MODEL_NAME")

# 检查是否成功读取（可选，用于调试）
if not api_key:
    raise ValueError("请检查 .env 文件是否包含 DOUBAO_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url=base_url
)

response = client.chat.completions.create(
    model=model,
    messages=[{"role": "user", "content": "你好"}]
)
print(response.choices[0].message.content)