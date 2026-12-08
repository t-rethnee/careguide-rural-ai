
from threading import Lock

from sentence_transformers import SentenceTransformer
from huggingface_hub.constants import HF_HUB_CACHE


# =====================================
# BGE-M3 Configuration
# =====================================

MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
MODEL_CACHE_DIR = HF_HUB_CACHE
EMBEDDING_DIMENSION = 1024

# Load model on CPU initially
model = None
_model_load_lock = Lock()


# =====================================
# Load Embedding Model
# =====================================

def load_embedding_model():
    global model

    if model is None:
        with _model_load_lock:
            if model is None:
                print("Loading BGE-M3 embedding model from the local Hugging Face cache...")

                model = SentenceTransformer(
                    MODEL_NAME,
                    revision=MODEL_REVISION,
                    cache_folder=MODEL_CACHE_DIR,
                    local_files_only=True,
                    model_kwargs={"use_safetensors": False},
                    device="cpu",
                )

                print("BGE-M3 model loaded successfully!")

    return model


# =====================================
# Generate Single Text Embedding
# =====================================

def generate_embedding(text: str) -> list[float]:

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text cannot be empty.")

    embedding_model = load_embedding_model()

    embedding = embedding_model.encode(
        text.strip(),
        normalize_embeddings=True,
        convert_to_numpy=True
    )

    if len(embedding) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"but received {len(embedding)}."
        )

    return embedding.tolist()


# =====================================
# Generate Multiple Text Embeddings
# =====================================

def generate_embeddings(
    texts: list[str],
    *,
    show_progress_bar: bool = True,
) -> list[list[float]]:

    if not texts:
        return []

    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("All texts must be non-empty strings.")

    embedding_model = load_embedding_model()

    embeddings = embedding_model.encode(
        texts,
        batch_size=4,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=show_progress_bar
    )

    if embeddings.shape[1] != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"but received {embeddings.shape[1]}."
        )

    return embeddings.tolist()
