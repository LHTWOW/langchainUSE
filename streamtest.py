import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda

# 加载环境变量（豆包密钥、地址）
load_dotenv()

# 1. 初始化豆包 LLM（兼容 OpenAI 格式）
llm = ChatOpenAI(
    api_key=os.getenv("DOUBAO_API_KEY"),
    base_url=os.getenv("DOUBAO_BASE_URL"),  # 例如 https://ark.cn-beijing.volces.com/api/v3
    model=os.getenv("DOUBAO_MODEL_NAME", "doubao-seed-2-0-pro-260215"),
    temperature=0.7,
)

# ========== 第一步：生成创意标题列表 ==========
title_prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一位资深科技博主，擅长用吸引人的标题概括技术主题。"),
    ("user", "请为「{topic}」这个技术主题想 3 个创意标题，用数字列表返回，不要额外说明。")
])

# 最简单的链：提示词 -> 模型 -> 字符串解析
title_chain = title_prompt | llm | StrOutputParser()

# ========== 第二步：根据选定标题生成文章大纲 ==========
outline_prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一位技术作家，擅长撰写结构清晰、深入浅出的技术文章。"),
    ("user",
     "基于以下标题：{title}\n为文章「{topic}」生成一份详细的大纲，包含引言、3-5个主要章节和总结，用 Markdown 格式返回。")
])

outline_chain = outline_prompt | llm | StrOutputParser()

# ========== 第三步：根据大纲扩写成完整文章 ==========
article_prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一位专业的技术文档工程师，能够将大纲扩展为生动、详细的技术文章。"),
    ("user", "请根据以下大纲，扩写成一篇完整的博客文章：\n\n{outline}\n\n要求：语言流畅，包含代码示例（如果相关），不少于800字。")
])

article_chain = article_prompt | llm | StrOutputParser()


# ========== 构建完整的流水线：将三个步骤串联 ==========
def generate_full_article(topic: str):
    """
    完整流水线：主题 -> 标题 -> 大纲 -> 文章
    """
    print(f"🚀 开始处理主题：{topic}\n")

    # 第一步：生成标题
    print("📝 第一步：生成创意标题...")
    titles = title_chain.invoke({"topic": topic})
    print(f"生成的标题列表：\n{titles}\n")

    # 从标题列表中提取第一个标题（假设用户选择了第一个）
    # 这里简单取第一行，实际应用中可能需要用户交互或解析
    first_title = titles.strip().split('\n')[0].strip()
    if first_title and first_title[0].isdigit():
        # 去掉序号，如 "1. " 或 "1、"
        first_title = first_title.split('.', 1)[-1].strip()
        first_title = first_title.split('、', 1)[-1].strip()

    print(f"📋 第二步：为标题「{first_title}」生成大纲...")
    outline = outline_chain.invoke({"title": first_title, "topic": topic})
    print(f"生成的大纲：\n{outline}\n")

    print("✍️ 第三步：根据大纲扩写成文章...")
    article = article_chain.invoke({"outline": outline})
    print("最终文章已生成！")

    return article


# ========== 高级用法：使用 LCEL 将整个流程声明为一条链 ==========
# 注意：这里演示如何用管道操作符将函数也串联起来
full_chain = (
        RunnablePassthrough.assign(  # 输入字典，开始添加字段
            titles=lambda x: title_chain.invoke({"topic": x["topic"]})
        )
        | RunnablePassthrough.assign(
    # 解析第一个标题
    first_title=lambda x: x["titles"].strip().split('\n')[0].split('.', 1)[-1].strip()
)
        | RunnablePassthrough.assign(
    outline=lambda x: outline_chain.invoke({"title": x["first_title"], "topic": x["topic"]})
)
        | RunnablePassthrough.assign(
    article=lambda x: article_chain.invoke({"outline": x["outline"]})
)
        | (lambda x: x["article"])  # 最终只输出文章
)

# ========== 运行示例 ==========
if __name__ == "__main__":
    topic = "LangChain 对接大模型的最佳实践"

    # 方式一：分步调用
    print("=" * 60)
    print("方式一：分步函数调用")
    print("=" * 60)
    final_article = generate_full_article(topic)
    print("\n" + "=" * 60)
    print("生成的最终文章（前200字）：")
    print(final_article[:200] + "...")

    # 方式二：使用 LCEL 链（一次性调用）
    print("\n" + "=" * 60)
    print("方式二：LCEL 声明式链调用")
    print("=" * 60)
    article_from_chain = full_chain.invoke({"topic": topic})
    print("\n文章预览：")
    print(article_from_chain[:200] + "...")