from sentence_transformers import SentenceTransformer
import numpy as np
import json

# Load embedding model once
model = SentenceTransformer("all-MiniLM-L6-v2")


# Generate embedding from text
def generate_embedding(text: str):

    if not text:
        text = ""

    embedding = model.encode(text)

    return embedding.tolist()


# Convert stored JSON embedding → numpy array
def load_embedding(embedding_json):

    return np.array(json.loads(embedding_json))


# Calculate similarity between two embeddings
def cosine_similarity(vec1, vec2):

    dot = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    if norm1 == 0 or norm2 == 0:
        return 0

    return dot / (norm1 * norm2)


# Find most similar issue
def find_most_similar_issue(new_embedding, db_issues):

    best_score = -1
    best_issue = None

    new_vec = np.array(new_embedding)

    for issue in db_issues:

        if not issue.embedding:
            continue

        stored_vec = load_embedding(issue.embedding)

        score = cosine_similarity(new_vec, stored_vec)

        if score > best_score:
            best_score = score
            best_issue = issue

    return best_issue, best_score
