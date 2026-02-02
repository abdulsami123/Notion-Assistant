"""
Notion API Parser for extracting text and code examples from nested pages.

This parser:
1. Connects to Notion API
2. Recursively traverses page hierarchies
3. Extracts all text content and code blocks
4. Handles different block types (paragraphs, headings, code, lists, etc.)
"""

import os
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import requests
import time
from dotenv import load_dotenv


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


class NotionParser:
    """Parser for extracting content from Notion pages"""
    
    BASE_URL = "https://api.notion.com/v1"
    VERSION = "2022-06-28"
    
    def __init__(self, api_key: str):
        """
        Initialize the Notion parser.
        
        Args:
            api_key: Your Notion integration token
        """
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Notion-Version": self.VERSION,
            "Content-Type": "application/json"
        }
    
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


def main():
    """Example usage"""
    # Get API key from environment variable
    api_key = os.getenv("NOTION_API_KEY")
    
    if not api_key:
        print("Error: NOTION_API_KEY environment variable not set")
        print("\nTo use this script:")
        print("1. Create an integration at https://www.notion.so/my-integrations")
        print("2. Share your page with the integration")
        print("3. Set the environment variable:")
        print("   export NOTION_API_KEY='your-key-here'")
        return
    
    # Your root page ID (get this from the page URL)
    # Example: https://www.notion.so/Your-Page-Title-a1b2c3d4e5f6...
    # The page ID is the part after the last dash
    root_page_id = input("Enter your Notion page ID: ").strip()
    
    if not root_page_id:
        print("Error: Page ID is required")
        return
    
    # Initialize parser
    parser = NotionParser(api_key)
    
    try:
        print("Parsing Notion pages...")
        content = parser.parse_page_recursive(root_page_id)
        
        # Export to markdown
        output_file = "notion_export_1.md"
        parser.export_to_markdown(content, output_file)
        
        print(f"\n✓ Successfully exported content to {output_file}")
        
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        print("Make sure:")
        print("1. Your API key is correct")
        print("2. The page is shared with your integration")
        print("3. The page ID is correct")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()