import re
import html

def clean_html_text(text: str, max_length: int = 400) -> str:
    """Strips HTML tags, unescapes HTML entities, normalizes whitespace, and truncates cleanly at word boundaries."""
    if not text:
        return ""
    
    # 1. Unescape HTML entities
    cleaned = html.unescape(text)
    
    # 2. Strip HTML tags (<p>, <br>, <div>, <span>, etc.)
    cleaned = re.sub(r'<[^>]+>', ' ', cleaned)
    
    # 3. Normalize whitespace & collapse line breaks
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    # 4. Smart truncation at word boundary if text exceeds max_length
    if len(cleaned) <= max_length:
        return cleaned
        
    truncated = cleaned[:max_length]
    last_space = truncated.rfind(' ')
    if last_space > 100:
        truncated = truncated[:last_space]
        
    return truncated.rstrip(',;.- ') + '...'
