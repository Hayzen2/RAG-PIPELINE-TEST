import os

from dotenv import load_dotenv
from google import genai

"""
    Create a new store (file search) in the Gemini API
    Reference: https://ai.google.dev/gemini-api/docs/file-search#file-search-stores
"""


def main():

    load_dotenv()  # Load environment variables from .env file

    # Get the API key from environment variables
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")
    embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL")

    if not api_key or not model or not embedding_model:
        print("Error: Missing required environment variables.")
        return

    # Initialize the Gemini client
    client = genai.Client(api_key=api_key)

    # Create a new store (file search)
    try:
        response = client.file_search_stores.create(
            config={
                "display_name": "Bot Knowledge Base",
                "embedding_model": embedding_model,
            }
        )
        print(f"Store created successfully: {response.name}")
    except RuntimeError as e:
        print(f"Error creating store: {e}")


if __name__ == "__main__":
    main()
