import os

from dotenv import load_dotenv
from google import genai

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask_question(question: str) -> str:
    """
    Ask a question to the Gemini API using the specified file search store.
    References:
    1. https://aistudio.google.com/docs/interactions-overview#how-it-works
    """
    load_dotenv()  # Load environment variables from .env file

    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    model = os.getenv("GEMINI_MODEL")
    file_search_id = os.getenv("GEMINI_FILE_SEARCH_ID")

    interaction = client.interactions.create(
        model=model,
        system_instruction=SYSTEM_PROMPT,
        input=question,
        tools=[
            {
                "type": "file_search",
                "file_search_store_names": [file_search_id],
            }
        ],
    )

    output = getattr(interaction, "output_text", None)
    if output is None:
        raise RuntimeError("Gemini returned no text response.")

    if not isinstance(output, str):
        raise TypeError("Gemini returned an unexpected response type.")

    return output


if __name__ == "__main__":
    question = input("Ask a question: ")
    answer = ask_question(question)
    print(answer)
