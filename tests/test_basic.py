"""
Basic tests for the extractor
"""
import sys
sys.path.insert(0, '.')

from src.utils import parse_repo_url, detect_file_type, parse_markdown_sections
from src.models import FileType


def test_parse_repo_url():
    """Test URL parsing"""
    # Full URL
    assert parse_repo_url("https://github.com/owner/repo") == "owner/repo"
    
    # Short format
    assert parse_repo_url("owner/repo") == "owner/repo"
    
    # With .git
    assert parse_repo_url("https://github.com/owner/repo.git") == "owner/repo"
    
    print("✅ test_parse_repo_url passed")


def test_detect_file_type():
    """Test file type detection"""
    assert detect_file_type("README.md") == FileType.MARKDOWN
    assert detect_file_type("script.py") == FileType.PYTHON
    assert detect_file_type("app.js") == FileType.JAVASCRIPT
    assert detect_file_type("component.ts") == FileType.TYPESCRIPT
    assert detect_file_type("notes.txt") == FileType.TEXT
    assert detect_file_type("image.png") == FileType.UNKNOWN
    
    print("✅ test_detect_file_type passed")


def test_parse_markdown_sections():
    """Test markdown parsing"""
    content = """# Main Title
Some content here

## Section 1
Content for section 1

### Subsection 1.1
More content

## Section 2
Content for section 2
"""
    
    sections = parse_markdown_sections(content)
    
    assert len(sections) == 4
    assert sections[0].level == 1
    assert sections[0].title == "Main Title"
    assert sections[1].level == 2
    assert sections[1].title == "Section 1"
    
    print("✅ test_parse_markdown_sections passed")


if __name__ == '__main__':
    print("Running tests...")
    print()
    
    test_parse_repo_url()
    test_detect_file_type()
    test_parse_markdown_sections()
    
    print()
    print("🎉 All tests passed!")