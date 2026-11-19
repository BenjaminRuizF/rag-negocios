import os
from dotenv import load_dotenv
from google import genai

load_dotenv("../.env")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
resp = client.models.generate_content(
    model=os.environ["GEMINI_MODEL"],
    contents="Responde solo con la palabra: funciona",
)
print(resp.text)
print(resp.usage_metadata)
