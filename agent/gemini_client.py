
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

# Load .env from the main project folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Read Gemini API key
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env file")

# Connect to Gemini
client = genai.Client(api_key=api_key)

# Test Gemini connection
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Say: Twiggy Genie Gemini connection successful!"
)

print(response.text)
