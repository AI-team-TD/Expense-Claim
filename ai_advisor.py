# ai_advisor.py

import os
from openai import OpenAI
from dotenv import load_dotenv


load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def get_ai_advice(amount: float, description: str) -> str:
    """
    AI gives a recommendation ONLY.
    This must never be treated as a decision.
    """

    prompt = f"""
You are an expense policy assistant.
Given the following expense, provide a short recommendation.

Amount: {amount}
Description: {description}

Respond in ONE sentence.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You help interpret expense policies."},
            {"role": "user", "content": prompt}
        ]
    )

    return response.choices[0].message.content.strip()
