from typing import Optional, List

from openai import OpenAI
import os

class OpenAIEmbedding:
    def __init__(self):
        self.openai_client = OpenAI()

    def generate_embedding( self, text: str, model: str = "text-embedding-3-small") -> Optional[List[float]]:
        try:
            response = self.openai_client.embeddings.create(input=text, model=model)
            return response.data[0].embedding
        except Exception as e:
            print(
                f"Error fetching embedding for text: '{text[:50]}...'. Error: {str(e)}"
            )
            return []

# emb = OpenAIEmbedding().generate_embedding("ABC")
# print(emb)
# print(len(emb))