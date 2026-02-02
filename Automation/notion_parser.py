"""
Notion API Parser for extracting text and code examples from nested pages.


"""

import os
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import requests
import time
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import execute_batch  
from transformers import AutoTokenizer, AutoModel
import torch
import torch.nn.functional as F
import re


# Load environment variables from the .env file
load_dotenv()

@dataclass
class NotionContent:
    """Represents extracted content from a Notion page"""
    page_id: str
    page_title: str
    content: List[Dict[str, Any]]
    children: List['NotionContent'] = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []

#  Dataclass for chunked content with embeddings
@dataclass
class ContentChunk:
    """Represents a chunk of content with its embedding"""
    page_id: str
    page_title: str
    topic: str
    content: str
    embedding: List[float]
    chunk_index: int


class NotionParser:
    """Parser for extracting content from Notion pages"""
    
    BASE_URL = "https://api.notion.com/v1"
    VERSION = "2022-06-28"
    
    def __init__(
        self, 
        api_key: str,
        db_connection_string: Optional[str] = None,
        embedding_model_name: str = "sentence-transformers/all-mpnet-base-v2",
        device: Optional[str] = None
    ):
        """
        Initialize the Notion parser.
        
        Args:
            api_key: Your Notion integration token
            db_connection_string: PostgreSQL connection string (optional)
            embedding_model_name: HuggingFace model name for embeddings
                Default: sentence-transformers/all-mpnet-base-v2 (768 dimensions)
                Other options:
                - sentence-transformers/all-MiniLM-L6-v2 (384 dimensions)
                - BAAI/bge-base-en-v1.5 (768 dimensions)
                - sentence-transformers/paraphrase-multilingual-mpnet-base-v2 (768 dimensions)
            device: Device to run model on ('cuda', 'cpu', or None for auto)
        """
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Notion-Version": self.VERSION,
            "Content-Type": "application/json"
        }
        
        # To Initialize HuggingFace model for embeddings
        self.tokenizer = None
        self.model = None
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self.embedding_model_name = embedding_model_name
        
        # Load model lazily (only when needed)
        self._model_loaded = False
        
        # To Initialize database connection
        self.db_conn = None
        if db_connection_string:
            self.db_conn = psycopg2.connect(db_connection_string)
    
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
    
    def get_page(self, page_id: str) -> Dict[str, Any]:
        """Get page metadata"""
        url = f"{self.BASE_URL}/pages/{page_id}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def get_block_children(self, block_id: str) -> List[Dict[str, Any]]:
        """Get all children blocks of a given block"""
        url = f"{self.BASE_URL}/blocks/{block_id}/children"
        all_blocks = []
        has_more = True
        start_cursor = None
        
        while has_more:
            params = {"page_size": 100}
            if start_cursor:
                params["start_cursor"] = start_cursor
            
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            all_blocks.extend(data.get("results", []))
            has_more = data.get("has_more", False)
            start_cursor = data.get("next_cursor")
            
            # Rate limiting
            time.sleep(0.3)
        
        return all_blocks
    
    def extract_text_from_rich_text(self, rich_text_array: List[Dict]) -> str:
        """Extract plain text from Notion's rich text format"""
        if not rich_text_array:
            return ""
        return "".join([rt.get("plain_text", "") for rt in rich_text_array])
    
    def get_page_title(self, page: Dict[str, Any]) -> str:
        """Extract title from page object"""
        properties = page.get("properties", {})
        
        # Try to find title property
        for prop_name, prop_value in properties.items():
            if prop_value.get("type") == "title":
                title_array = prop_value.get("title", [])
                return self.extract_text_from_rich_text(title_array)
        
        return "Untitled"
    
    def parse_block(self, block: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse a single block and extract its content.
        
        Returns a dictionary with:
        - type: block type
        - content: extracted text/code
        - language: (for code blocks)
        - level: (for headings)
        """
        block_type = block.get("type")
        block_data = block.get(block_type, {})
        
        result = {
            "type": block_type,
            "id": block.get("id")
        }
        
        # Handle different block types
        if block_type in ["paragraph", "quote", "callout"]:
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
        
        elif block_type in ["heading_1", "heading_2", "heading_3"]:
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
            result["level"] = int(block_type.split("_")[1])
        
        elif block_type == "code":
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
            result["language"] = block_data.get("language", "plain text")
        
        elif block_type in ["bulleted_list_item", "numbered_list_item"]:
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
        
        elif block_type == "to_do":
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
            result["checked"] = block_data.get("checked", False)
        
        elif block_type == "toggle":
            result["content"] = self.extract_text_from_rich_text(
                block_data.get("rich_text", [])
            )
        
        elif block_type == "child_page":
            result["content"] = block_data.get("title", "")
            result["is_child_page"] = True
        
        elif block_type == "divider":
            result["content"] = "---"
        
        else:
            # For unsupported blocks, try to get any text
            if "rich_text" in block_data:
                result["content"] = self.extract_text_from_rich_text(
                    block_data.get("rich_text", [])
                )
            else:
                result["content"] = ""
        
        return result
    
    def parse_page_recursive(
        self, 
        page_id: str, 
        depth: int = 0,
        max_depth: int = 10
    ) -> NotionContent:
        """
        Recursively parse a page and all its child pages.
        
        Args:
            page_id: The Notion page ID
            depth: Current recursion depth
            max_depth: Maximum depth to traverse
            
        Returns:
            NotionContent object with all extracted content
        """
        if depth > max_depth:
            print(f"Max depth reached at {page_id}")
            return None
        
        # Get page metadata
        page = self.get_page(page_id)
        page_title = self.get_page_title(page)
        
        print(f"{'  ' * depth}Parsing: {page_title}")
        
        # Get all blocks on the page
        blocks = self.get_block_children(page_id)
        
        content = []
        child_pages = []
        
        for block in blocks:
            parsed_block = self.parse_block(block)
            
            if parsed_block:
                content.append(parsed_block)
                
                # If this block has children (nested blocks), get them too
                if block.get("has_children"):
                    if parsed_block.get("is_child_page"):
                        # This is a child page, parse it recursively
                        child_page_id = block.get("id")
                        child_content = self.parse_page_recursive(
                            child_page_id, 
                            depth + 1, 
                            max_depth
                        )
                        if child_content:
                            child_pages.append(child_content)
                    else:
                        # This is nested content (like nested lists), get it
                        nested_blocks = self.get_block_children(block.get("id"))
                        for nested_block in nested_blocks:
                            nested_parsed = self.parse_block(nested_block)
                            if nested_parsed:
                                content.append({
                                    **nested_parsed,
                                    "nested_under": block.get("id")
                                })
        
        return NotionContent(
            page_id=page_id,
            page_title=page_title,
            content=content,
            children=child_pages
        )
    
    def export_to_text(
        self, 
        notion_content: NotionContent, 
        indent: int = 0
    ) -> str:
        """
        Export NotionContent to a readable text format.
        
        Args:
            notion_content: The NotionContent object
            indent: Indentation level for nested pages
            
        Returns:
            Formatted text string
        """
        output = []
        prefix = "  " * indent
        
        # Add page title
        output.append(f"{prefix}{'=' * 60}")
        output.append(f"{prefix}PAGE: {notion_content.page_title}")
        output.append(f"{prefix}{'=' * 60}\n")
        
        # Add content
        for block in notion_content.content:
            block_type = block.get("type")
            content = block.get("content", "").strip()
            
            if not content and block_type not in ["divider"]:
                continue
            
            if block_type == "heading_1":
                output.append(f"{prefix}\n# {content}\n")
            elif block_type == "heading_2":
                output.append(f"{prefix}\n## {content}\n")
            elif block_type == "heading_3":
                output.append(f"{prefix}\n### {content}\n")
            elif block_type == "code":
                language = block.get("language", "")
                output.append(f"{prefix}\n```{language}")
                output.append(f"{prefix}{content}")
                output.append(f"{prefix}```\n")
            elif block_type == "bulleted_list_item":
                output.append(f"{prefix}• {content}")
            elif block_type == "numbered_list_item":
                output.append(f"{prefix}1. {content}")
            elif block_type == "to_do":
                checked = "✓" if block.get("checked") else "☐"
                output.append(f"{prefix}{checked} {content}")
            elif block_type == "divider":
                output.append(f"{prefix}---")
            elif block_type == "quote":
                output.append(f"{prefix}> {content}")
            else:
                output.append(f"{prefix}{content}")
        
        # Add child pages
        for child in notion_content.children:
            output.append("\n")
            output.append(self.export_to_text(child, indent + 1))
        
        return "\n".join(output)
    
    def export_to_markdown(
        self, 
        notion_content: NotionContent, 
        filepath: str
    ):
        """Export content to a markdown file"""
        text_content = self.export_to_text(notion_content)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(text_content)
        
        print(f"Exported to: {filepath}")
    
    #  Method to chunk content by topics (# headings)
    def chunk_by_topics(
        self, 
        notion_content: NotionContent,
        parent_path: str = ""
    ) -> List[Dict[str, Any]]:
        """
        Chunk content by topics using # headings as separators.
        
        Args:
            notion_content: The NotionContent object
            parent_path: Path of parent topics (for nested pages)
            
        Returns:
            List of chunks with topic, content, page_id, and page_title
        """
        chunks = []
        current_topic = None
        current_content = []
        
        # Build the full path for this page
        current_path = f"{parent_path}/{notion_content.page_title}" if parent_path else notion_content.page_title
        
        for block in notion_content.content:
            block_type = block.get("type")
            content = block.get("content", "").strip()
            
            # Skip empty blocks
            if not content and block_type not in ["divider", "code"]:
                continue
            
            # Check if this is a heading (topic separator)
            if block_type == "heading_1":
                # Save previous chunk if exists
                if current_topic and current_content:
                    chunk_text = "\n".join(current_content)
                    chunks.append({
                        "page_id": notion_content.page_id,
                        "page_title": notion_content.page_title,
                        "topic": f"{current_path} > {current_topic}",
                        "content": chunk_text
                    })
                
                # Start new chunk
                current_topic = content
                current_content = [f"# {content}"]
            
            else:
                # Add content to current chunk
                if block_type == "heading_2":
                    current_content.append(f"\n## {content}\n")
                elif block_type == "heading_3":
                    current_content.append(f"\n### {content}\n")
                elif block_type == "code":
                    language = block.get("language", "")
                    current_content.append(f"\n```{language}\n{content}\n```\n")
                elif block_type == "bulleted_list_item":
                    current_content.append(f"• {content}")
                elif block_type == "numbered_list_item":
                    current_content.append(f"1. {content}")
                elif block_type == "to_do":
                    checked = "✓" if block.get("checked") else "☐"
                    current_content.append(f"{checked} {content}")
                elif block_type == "divider":
                    current_content.append("---")
                elif block_type == "quote":
                    current_content.append(f"> {content}")
                else:
                    current_content.append(content)
        
        # Save final chunk if exists
        if current_topic and current_content:
            chunk_text = "\n".join(current_content)
            chunks.append({
                "page_id": notion_content.page_id,
                "page_title": notion_content.page_title,
                "topic": f"{current_path} > {current_topic}",
                "content": chunk_text
            })
        
        # If no headings were found, treat entire page as one chunk
        if not chunks and current_content:
            chunk_text = "\n".join(current_content)
            chunks.append({
                "page_id": notion_content.page_id,
                "page_title": notion_content.page_title,
                "topic": current_path,
                "content": chunk_text
            })
        
        # Process child pages recursively
        for child in notion_content.children:
            child_chunks = self.chunk_by_topics(child, current_path)
            chunks.extend(child_chunks)
        
        return chunks
    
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
    
    #  Storing chunks in PostgreSQL with embeddings
    def store_chunks_in_db(
        self,
        chunks: List[Dict[str, Any]],
        table_name: str = "notion_content"
    ):
        """
        Store chunked content with embeddings in PostgreSQL.
        
        Args:
            chunks: List of content chunks
            table_name: Name of the PostgreSQL table
        """
        if not self.db_conn:
            raise ValueError("Database connection not initialized.")
        
        cursor = self.db_conn.cursor()
        
        # Prepare data for insertion
        chunk_records = []
        
        print(f"\nGenerating embeddings for {len(chunks)} chunks...")
        
        for idx, chunk in enumerate(chunks):
            print(f"  Processing chunk {idx + 1}/{len(chunks)}: {chunk['topic'][:50]}...")
            
            # Generate embedding
            embedding = self.generate_embedding(chunk['content'])
            
            chunk_records.append({
                'page_id': chunk['page_id'],
                'page_title': chunk['page_title'],
                'topic': chunk['topic'],
                'content': chunk['content'],
                'embedding': embedding,
                'chunk_index': idx
            })
        
        # Insert into database
        print(f"\nInserting {len(chunk_records)} records into {table_name}...")
        
        #  Use execute_batch instead of execute_values for vector casting 
        # -- issue with upload : execute_values doesn't handle ::vector cast properly
        insert_query = f"""
            INSERT INTO {table_name} 
            (page_id, page_title, topic, content, embedding, chunk_index, created_at)
            VALUES (%s, %s, %s, %s, %s::vector, %s, NOW())
            ON CONFLICT (page_id, chunk_index) 
            DO UPDATE SET
                page_title = EXCLUDED.page_title,
                topic = EXCLUDED.topic,
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                updated_at = NOW()
        """
        
        # Prepare values for batch insert
        values = [
            (
                record['page_id'],
                record['page_title'],
                record['topic'],
                record['content'],
                record['embedding'],
                record['chunk_index']
            )
            for record in chunk_records
        ]
        
        # Execute batch insert (more efficient than one-by-one)
        execute_batch(cursor, insert_query, values, page_size=100)
        self.db_conn.commit()
        
        print(f"✓ Successfully inserted {len(chunk_records)} chunks into database")
        
        cursor.close()
    
    # This is the main method to parse and store in database
    def parse_and_store(
        self,
        page_id: str,
        table_name: str = "notion_content",
        max_depth: int = 10
    ):
        """
        Parse Notion pages and store in PostgreSQL with embeddings.
        
        Args:
            page_id: Root Notion page ID
            table_name: PostgreSQL table name
            max_depth: Maximum depth to traverse
        """
        # Parse the Notion content
        print("Parsing Notion pages...")
        content = self.parse_page_recursive(page_id, max_depth=max_depth)
        
        # Chunk by topics
        print("\nChunking content by topics...")
        chunks = self.chunk_by_topics(content)
        print(f"Created {len(chunks)} chunks")
        
        # Store in database with embeddings
        self.store_chunks_in_db(chunks, table_name)
    
    # Helper method to create the database table
    def create_table(self, table_name: str = "notion_content"):
        """
        Create the PostgreSQL table with pgvector extension.
        
        Args:
            table_name: Name of the table to create
        """
        if not self.db_conn:
            raise ValueError("Database connection not initialized.")
        
        cursor = self.db_conn.cursor()
        
        # Enable pgvector extension
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Create table
        #  all-mpnet-base-v2 produces 768-dimensional vectors (well under 2k limit) 
        # first time usage not needed afterwards 
        create_table_query = f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id SERIAL PRIMARY KEY,
                page_id TEXT NOT NULL,
                page_title TEXT NOT NULL,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding vector(768) NOT NULL,
                chunk_index INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(page_id, chunk_index)
            );
            
            -- Create index for vector similarity search
            CREATE INDEX IF NOT EXISTS {table_name}_embedding_idx 
            ON {table_name} 
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100);
            
            -- Create index for page lookups
            CREATE INDEX IF NOT EXISTS {table_name}_page_id_idx 
            ON {table_name} (page_id);
            
            -- Create index for topic search
            CREATE INDEX IF NOT EXISTS {table_name}_topic_idx 
            ON {table_name} (topic);
        """
        
        cursor.execute(create_table_query)
        self.db_conn.commit()
        
        print(f"✓ Table '{table_name}' created successfully")
        
        cursor.close()
    
    #  Semantic search using embeddings
    def semantic_search(
        self,
        query: str,
        table_name: str = "notion_content",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic search using embedding similarity.
        
        Args:
            query: Search query
            table_name: Table to search in
            limit: Number of results to return
            
        Returns:
            List of matching chunks with similarity scores
        """
        if not self.db_conn:
            raise ValueError("Database connection not initialized.")
        
        # Generate embedding for query
        query_embedding = self.generate_embedding(query)
        
        cursor = self.db_conn.cursor()
        
        # Search using cosine similarity
        search_query = f"""
            SELECT 
                id,
                page_id,
                page_title,
                topic,
                content,
                chunk_index,
                1 - (embedding <=> %s::vector) as similarity
            FROM {table_name}
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """
        
        cursor.execute(search_query, (query_embedding, query_embedding, limit))
        results = cursor.fetchall()
        
        cursor.close()
        
        # Format results
        formatted_results = []
        for row in results:
            formatted_results.append({
                "id": row[0],
                "page_id": row[1],
                "page_title": row[2],
                "topic": row[3],
                "content": row[4],
                "chunk_index": row[5],
                "similarity": row[6]
            })
        
        return formatted_results



def main():
    """Example usage"""
    # Get API keys from environment variables
    notion_api_key = os.getenv("NOTION_API_KEY")
    db_connection_string = os.getenv("DATABASE_URL")
    
    if not notion_api_key:
        print("Error: NOTION_API_KEY environment variable not set")
        print("\nRequired environment variables:")
        print("  - NOTION_API_KEY: Your Notion integration token")
        print("  - DATABASE_URL: PostgreSQL connection string")
        return
    
    if not db_connection_string:
        print("Error: DATABASE_URL environment variable not set")
        print("Example: postgresql://user:password@localhost:5432/dbname")
        return
    
    # Your root page ID
    root_page_id = input("Enter your Notion page ID: ").strip()
    
    if not root_page_id:
        print("Error: Page ID is required")
        return
    
    # Table name
    table_name = input("Enter table name (default: notion_content): ").strip() or "notion_content"
    
    # Initialize parser
    parser = NotionParser(
        api_key=notion_api_key,
        db_connection_string=db_connection_string
    )
    
    try:
        # Create table if it doesn't exist
        print("\nCreating database table...")
        parser.create_table(table_name)
        
        # Parse and store
        parser.parse_and_store(root_page_id, table_name)
        
        print(f"\n✓ Successfully stored content in '{table_name}' table")
        
        # Example semantic search
        print("\n" + "="*60)
        print("Testing semantic search...")
        test_query = input("Enter a search query (or press Enter to skip): ").strip()
        
        if test_query:
            results = parser.semantic_search(test_query, table_name, limit=3)
            print(f"\nTop {len(results)} results for '{test_query}':\n")
            
            for i, result in enumerate(results, 1):
                print(f"{i}. Topic: {result['topic']}")
                print(f"   Similarity: {result['similarity']:.4f}")
                print(f"   Content preview: {result['content'][:100]}...")
                print()
        
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        print("Make sure:")
        print("1. Your API key is correct")
        print("2. The page is shared with your integration")
        print("3. The page ID is correct")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Close database connection
        if parser.db_conn:
            parser.db_conn.close()


if __name__ == "__main__":
    main()