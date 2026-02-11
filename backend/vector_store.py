import numpy as np
from document_processor import generate_embedding
import math

class VectorStore:
    def __init__(self):
        self.documents = []  # List of dicts: {"vector": list, "text": str, "metadata": dict}

    def store_embedding(self, text: str, metadata: dict):
        """Store text chunk with its embedding."""
        embedding = generate_embedding(text)
        self.documents.append({
            "vector": embedding,
            "text": text,
            "metadata": metadata
        })

    def search_similar(self, query_embedding: list, top_k: int = 5) -> list:
        """Search for similar vectors using cosine similarity."""
        similarities = []
        for doc in self.documents:
            sim = self.cosine_similarity(query_embedding, doc["vector"])
            similarities.append((sim, doc))
        
        # Sort by similarity descending
        similarities.sort(key=lambda x: x[0], reverse=True)
        
        # Return top_k
        results = similarities[:top_k]
        return [{"text": res[1]["text"], "metadata": res[1]["metadata"]} for res in results]

    @staticmethod
    def cosine_similarity(vec1, vec2):
        """Calculate cosine similarity between two vectors."""
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0
        return dot_product / (norm1 * norm2)
