from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
import os
from dotenv import load_dotenv

load_dotenv()
print("API_KEY:", os.getenv("DOUBAO_API_KEY")[:5] + "...")  # 只显示前几位
print("BASE_URL:", os.getenv("DOUBAO_BASE_URL"))
print("MODEL:", os.getenv("DOUBAO_MODEL_NAME"))

llm = ChatOpenAI(
    api_key=os.getenv("DOUBAO_API_KEY"),
    base_url=os.getenv("DOUBAO_BASE_URL"),   # 例如 "https://ark.cn-beijing.volces.com/api/v3"
    model=os.getenv("DOUBAO_MODEL_NAME"),    # 例如 "doubao-seed-1.6"
    temperature=0.7,
    max_tokens=1024,
    # 如果服务商需要特殊请求头，可添加：
    # default_headers={"X-Some-Header": "value"}
)

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是专业的AI助手，必须用中文详细回答用户问题，回答长度不少于50字，禁止返回空内容。"),
    ("user", "{question}")
])

chain = prompt | llm | StrOutputParser()

if __name__ == "__main__":
    question = "LangChain对接豆包的核心步骤是什么？"
    answer = chain.invoke({"question": question})
    print("豆包回答：", answer)