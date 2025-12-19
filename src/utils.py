"""
Utility functions
"""
import re
from pathlib import Path
from typing import List
from .models import FileType, DocumentSection


def parse_repo_url(url: str) -> str:
    """
    Extract owner/repo from GitHub URL
    
    Examples:
        https://github.com/owner/repo -> owner/repo
        github.com/owner/repo -> owner/repo
        owner/repo -> owner/repo
    """
    patterns = [
        r'github\.com[:/]([^/]+/[^/\.]+)',
        r'^([^/]+/[^/]+)$'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1).rstrip('/')
    
    raise ValueError(f"Invalid GitHub URL: {url}")


def detect_file_type(filename: str) -> FileType:
    """Detect file type from filename"""
    ext = Path(filename).suffix.lower()
    name = Path(filename).stem.lower()
    
    # Documentation
    if ext == '.md':
        return FileType.MARKDOWN
    elif ext == '.txt':
        return FileType.TEXT
    
    # Code
    elif ext == '.py':
        return FileType.PYTHON
    elif ext == '.js':
        return FileType.JAVASCRIPT
    elif ext == '.ts':
        return FileType.TYPESCRIPT
    
    # By name
    elif any(n in name for n in ['readme', 'changelog', 'contributing', 'license']):
        return FileType.TEXT
    
    return FileType.UNKNOWN


def parse_markdown_sections(content: str) -> List[DocumentSection]:
    """
    Parse markdown content into sections
    
    Args:
        content: Markdown text
        
    Returns:
        List of DocumentSection objects
    """
    sections = []
    lines = content.split('\n')
    current_section = None
    current_content = []
    line_number = 0
    
    for i, line in enumerate(lines):
        # Match headers: # Header, ## Header, etc.
        header_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        
        if header_match:
            # Save previous section
            if current_section:
                sections.append(DocumentSection(
                    level=current_section['level'],
                    title=current_section['title'],
                    content='\n'.join(current_content).strip(),
                    line_number=line_number
                ))
            
            # Start new section
            current_section = {
                'level': len(header_match.group(1)),
                'title': header_match.group(2).strip()
            }
            current_content = []
            line_number = i
        else:
            current_content.append(line)
    
    # Add last section
    if current_section:
        sections.append(DocumentSection(
            level=current_section['level'],
            title=current_section['title'],
            content='\n'.join(current_content).strip(),
            line_number=line_number
        ))
    
    return sections


def extract_python_docstrings(code: str) -> List[dict]:
    """Extract docstrings from Python code"""
    docstrings = []
    
    # Match """ or ''' docstrings
    pattern = r'"""(.*?)"""|\'\'\'(.*?)\'\'\''
    matches = re.finditer(pattern, code, re.DOTALL)
    
    for match in matches:
        docstring = match.group(1) or match.group(2)
        if docstring and len(docstring.strip()) > 20:
            docstrings.append({
                'content': docstring.strip(),
                'type': 'docstring',
                'length': len(docstring.strip())
            })
    
    return docstrings


def extract_jsdoc(code: str) -> List[dict]:
    """Extract JSDoc comments from JavaScript/TypeScript"""
    docstrings = []
    
    # Match /** ... */ comments
    pattern = r'/\*\*(.*?)\*/'
    matches = re.finditer(pattern, code, re.DOTALL)
    
    for match in matches:
        docstring = match.group(1)
        if docstring and len(docstring.strip()) > 20:
            docstrings.append({
                'content': docstring.strip(),
                'type': 'jsdoc',
                'length': len(docstring.strip())
            })
    
    return docstrings


def count_words(text: str) -> int:
    """Count words in text"""
    return len(text.split())


def count_lines(text: str) -> int:
    """Count lines in text"""
    return len(text.splitlines())