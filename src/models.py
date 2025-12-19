"""
Data models for the documentation extractor
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class FileType(str, Enum):
    """File types we support"""
    MARKDOWN = "markdown"
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    TEXT = "text"
    UNKNOWN = "unknown"


class ExtractionStatus(str, Enum):
    """Status of extraction"""
    SUCCESS = "success"
    PARTIAL = "partial_success"
    FAILED = "failed"


class DocumentSection(BaseModel):
    """A section in documentation"""
    level: int = Field(description="Header level (1-6)")
    title: str = Field(description="Section title")
    content: str = Field(description="Section content")
    line_number: Optional[int] = Field(default=None, description="Starting line number")


class CodeDocumentation(BaseModel):
    """Code documentation info"""
    file_path: str = Field(description="Path to code file")
    file_type: str = Field(description="Type of code file")
    docstrings: List[Dict[str, Any]] = Field(default_factory=list, description="Extracted docstrings")
    size: int = Field(default=0, description="File size in bytes")


class RepositoryMetadata(BaseModel):
    """Repository information"""
    name: str
    full_name: str
    description: Optional[str] = None
    url: str
    language: Optional[str] = None
    stars: int = 0
    forks: int = 0
    topics: List[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    has_wiki: bool = False
    default_branch: str = "main"


class ReadmeData(BaseModel):
    """README file data"""
    filename: str
    path: str
    content: str
    size: int
    sections: List[DocumentSection] = Field(default_factory=list)
    word_count: int = 0
    line_count: int = 0


class DocumentationFile(BaseModel):
    """A documentation file"""
    filename: str
    path: str
    content: str
    size: int
    file_type: str
    word_count: int = 0
    line_count: int = 0
    sections: Optional[List[DocumentSection]] = None


class Statistics(BaseModel):
    """Extraction statistics"""
    has_readme: bool = False
    documentation_files_count: int = 0
    code_files_with_docs: int = 0
    total_words: int = 0
    total_lines: int = 0
    total_docstrings: int = 0


class ExtractionResult(BaseModel):
    """Final result"""
    status: str
    metadata: RepositoryMetadata
    readme: Optional[ReadmeData] = None
    documentation_files: List[DocumentationFile] = Field(default_factory=list)
    code_documentation: List[CodeDocumentation] = Field(default_factory=list)
    combined_markdown: str = ""
    statistics: Statistics = Field(default_factory=Statistics)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)