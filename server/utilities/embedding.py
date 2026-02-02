
from transformers import AutoTokenizer, AutoModel
import torch
import torch.nn.functional as F
from typing import List,Optional


class EmbeddingGenerator:    
    def __init__(
        self, 
        embedding_model_name: str = "sentence-transformers/all-mpnet-base-v2",
        device: Optional[str] = None
    ):
        """
        Initialize the Notion parser.
        
        Args:
            embedding_model_name: HuggingFace model name for embeddings
                Default: sentence-transformers/all-mpnet-base-v2 (768 dimensions)
                Other options:
                - sentence-transformers/all-MiniLM-L6-v2 (384 dimensions)
                - BAAI/bge-base-en-v1.5 (768 dimensions)
                - sentence-transformers/paraphrase-multilingual-mpnet-base-v2 (768 dimensions)
            device: Device to run model on ('cuda', 'cpu', or None for auto)
        """

        
        # To Initialize HuggingFace model for embeddings
        self.tokenizer = None
        self.model = None
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self.embedding_model_name = embedding_model_name
        
        # Load model lazily (only when needed)
        self._model_loaded = False
        

    
    def _load_embedding_model(self):
        """ Lazy load the HuggingFace embedding model"""
        if not self._model_loaded:
            print(f"Loading embedding model: {self.embedding_model_name}")
            self.tokenizer = AutoTokenizer.from_pretrained(self.embedding_model_name)
            self.model = AutoModel.from_pretrained(self.embedding_model_name)
            self.model.to(self.device)
            self.model.eval()
            self._model_loaded = True
            print(f"Model loaded on {self.device}")

    #  Generate embeddings using HuggingFace model: default one in this case
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for text using sentence-transformers model.
        
        Args:
            text: Text to generate embedding for
            
        Returns:
            Embedding vector as list of floats
            Default model (all-mpnet-base-v2): 768 dimensions
        """
        # Load model if not already loaded
        self._load_embedding_model()
        
        # Clean text for embedding
        cleaned_text = text.strip()
        
        # Tokenize
        inputs = self.tokenizer(
            cleaned_text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512
        ).to(self.device)
        
        # Generate embeddings
        with torch.no_grad():
            outputs = self.model(**inputs)
            # Use mean pooling on the last hidden state
            embeddings = self._mean_pooling(outputs.last_hidden_state, inputs['attention_mask'])
            # Normalize embeddings
            embeddings = F.normalize(embeddings, p=2, dim=1)
        
        # Convert to list and return
        return embeddings[0].cpu().tolist()
    
    def _mean_pooling(self, token_embeddings, attention_mask):
        """ Helper function for mean pooling"""
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        sum_embeddings = torch.sum(token_embeddings * input_mask_expanded, dim=1)
        sum_mask = torch.clamp(input_mask_expanded.sum(dim=1), min=1e-9)
        return sum_embeddings / sum_mask
    

embedding_generator = EmbeddingGenerator()