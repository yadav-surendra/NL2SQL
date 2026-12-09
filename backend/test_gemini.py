
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env")

llm = ChatGoogleGenerativeAI(
    model=model_name,
    google_api_key=api_key,
    thinking_level="minimal",
    timeout=60,
    max_retries=1,
    max_output_tokens=256
)

response = llm.invoke(
    "Return only: SELECT name FROM customers;"
)

print("Gemini connection successful!")
print(response.content)
