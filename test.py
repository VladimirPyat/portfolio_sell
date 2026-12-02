from openai import OpenAI
import os
from dotenv import load_dotenv

# Загружаем api key
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=api_key)

try:
    models = client.models.list()
    print("✅ Успех! Прозрачный прокси работает!")
    print(f"Получено моделей: {len(models.data)}")
    for m in models.data[:3]:
        print(f"  - {m.id}")
except Exception as e:
    print(f"❌ Ошибка: {e}")
