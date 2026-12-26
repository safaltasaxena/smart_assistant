import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

def test_gemini():
    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents="Hello, Gemini! How are you today?",
    )
    assert response is not None
    assert response.text
    print("Gemini response:", response.text)

if __name__ == "__main__":
    test_gemini()
