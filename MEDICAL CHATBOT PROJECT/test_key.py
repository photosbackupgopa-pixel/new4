from langchain_openai import ChatOpenAI
import os

key = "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"

print(f"Testing Key: {key[:10]}...")

try:
    llm = ChatOpenAI(
        model="openai/gpt-oss-120b",
        openai_api_key=key,
        openai_api_base="https://openrouter.ai/api/v1"
    )
    print("Invoking...")
    response = llm.invoke("Hello")
    print(f"Success: {response.content}")
except Exception as e:
    print(f"FAILED: {e}")
