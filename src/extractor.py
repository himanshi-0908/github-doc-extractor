"""
Production-Ready GitHub Documentation Extractor
Handles ALL edge cases and tail risks
"""
from typing import Optional, List
import logging
import time
from datetime import datetime

from github import Github, GithubException, RateLimitExceededException
import mistune

from .models import (
    ExtractionResult, ExtractionStatus, RepositoryMetadata,
    ReadmeData, DocumentationFile, CodeDocumentation,
    Statistics, FileType
)
from .utils import (
    parse_repo_url, detect_file_type, parse_markdown_sections,
    extract_python_docstrings, extract_jsdoc,
    count_words, count_lines
)


# Constants for safety limits
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB per file
MAX_README_SIZE = 10 * 1024 * 1024  # 10MB for README
MAX_TOTAL_SIZE = 50 * 1024 * 1024  # 50MB total
TIMEOUT_SECONDS = 240  # 4 minutes max execution


class GitHubExtractor:
    """Extract documentation from GitHub repositories - Production Ready"""
    
    def __init__(self, token: Optional[str] = None):
        """
        Initialize extractor with safety checks
        
        Args:
            token: GitHub personal access token (optional but recommended)
        """
        self.github = Github(token) if token else Github()
        self.markdown_parser = mistune.create_markdown()
        self.logger = logging.getLogger(__name__)
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.total_size = 0  # Track total data size
        self.start_time = time.time()
        self.has_token = bool(token)
        
        # Check rate limit on init
        self._check_rate_limit()
    
    def _check_rate_limit(self):
        """Check GitHub API rate limit"""
        try:
            rate_limit = self.github.get_rate_limit()
            remaining = rate_limit.core.remaining
            
            if remaining < 10:
                warning = f"Low API rate limit: {remaining} requests remaining"
                self.warnings.append(warning)
                self.logger.warning(warning)
                
                if remaining == 0:
                    reset_time = rate_limit.core.reset
                    error = f"Rate limit exceeded. Resets at {reset_time}"
                    self.errors.append(error)
                    raise Exception(error)
            
            self.logger.info(f"API rate limit: {remaining} requests remaining")
            
        except Exception as e:
            self.warnings.append(f"Could not check rate limit: {str(e)}")
    
    def _check_timeout(self):
        """Check if execution is taking too long"""
        elapsed = time.time() - self.start_time
        if elapsed > TIMEOUT_SECONDS:
            raise TimeoutError(f"Extraction timeout after {elapsed:.1f} seconds")
    
    def _check_size_limit(self, size: int):
        """Check if we're exceeding size limits"""
        self.total_size += size
        if self.total_size > MAX_TOTAL_SIZE:
            raise MemoryError(f"Total data size exceeds {MAX_TOTAL_SIZE / 1024 / 1024}MB limit")
    
    async def extract(
        self,
        repo_url: str,
        max_files: int = 100,
        include_code_docs: bool = True
    ) -> ExtractionResult:
        """
        Extract documentation with full error handling
        
        Args:
            repo_url: GitHub repository URL
            max_files: Maximum files to process
            include_code_docs: Extract code documentation
            
        Returns:
            ExtractionResult with all data or detailed error info
        """
        try:
            # Validate and parse URL
            try:
                repo_name = parse_repo_url(repo_url)
                self.logger.info(f"Extracting from: {repo_name}")
            except ValueError as e:
                return self._create_error_result(
                    f"Invalid GitHub URL format: {str(e)}\n"
                    f"Expected format: https://github.com/owner/repo or owner/repo"
                )
            
            # Get repository with detailed error handling
            try:
                repo = self.github.get_repo(repo_name)
            except GithubException as e:
                if e.status == 404:
                    return self._create_error_result(
                        f"Repository not found: {repo_name}\n"
                        f"Possible reasons:\n"
                        f"- Repository doesn't exist\n"
                        f"- Repository is private (add GitHub token)\n"
                        f"- URL typo"
                    )
                elif e.status == 403:
                    return self._create_error_result(
                        f"Access forbidden: {repo_name}\n"
                        f"This is a private repository.\n"
                        f"Add a GitHub token with 'repo' scope to access it."
                    )
                elif e.status == 401:
                    return self._create_error_result(
                        "Invalid GitHub token.\n"
                        "Please check your token and try again."
                    )
                else:
                    return self._create_error_result(
                        f"GitHub API error: {str(e)}\n"
                        f"Status code: {e.status}"
                    )
            
            # Check if repo is empty
            try:
                repo.get_contents("")
            except GithubException as e:
                if "empty" in str(e).lower():
                    self.warnings.append("Repository appears to be empty")
            
            # Extract with timeout checks
            metadata = self._extract_metadata(repo)
            
            self._check_timeout()
            readme = self._extract_readme(repo)
            
            self._check_timeout()
            doc_files = self._extract_doc_files(repo, max_files)
            
            code_docs = []
            if include_code_docs:
                self._check_timeout()
                code_docs = self._extract_code_docs(repo, max_files // 2)
            
            # Create combined markdown (with size check)
            combined_md = self._create_combined_markdown(
                metadata, readme, doc_files
            )
            
            # Calculate stats
            stats = self._calculate_stats(readme, doc_files, code_docs)
            
            # Add helpful warnings if no docs found
            if not readme and not doc_files and not code_docs:
                self.warnings.append(
                    "No documentation found in this repository. "
                    "This could be a new or empty repository."
                )
            
            # Determine status
            status = self._determine_status()
            
            # Final rate limit check
            self._check_rate_limit()
            
            return ExtractionResult(
                status=status,
                metadata=metadata,
                readme=readme,
                documentation_files=doc_files,
                code_documentation=code_docs,
                combined_markdown=combined_md,
                statistics=stats,
                errors=self.errors.copy(),
                warnings=self.warnings.copy()
            )
            
        except RateLimitExceededException as e:
            return self._create_error_result(
                "GitHub API rate limit exceeded.\n"
                f"Reset time: {e.reset_time}\n"
                "Solution: Add a GitHub personal access token to increase limit from 60 to 5000 requests/hour"
            )
        
        except TimeoutError as e:
            return self._create_error_result(
                f"Extraction timeout: {str(e)}\n"
                "This repository is too large.\n"
                "Try reducing 'maxFiles' parameter or extract specific folders only."
            )
        
        except MemoryError as e:
            return self._create_error_result(
                f"Memory limit exceeded: {str(e)}\n"
                "This repository has very large files.\n"
                "Try reducing 'maxFiles' parameter."
            )
        
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}\n{type(e).__name__}"
            self.logger.error(error_msg, exc_info=True)
            return self._create_error_result(error_msg)
    
    def _extract_metadata(self, repo) -> RepositoryMetadata:
        """Extract repository metadata with fallbacks"""
        try:
            return RepositoryMetadata(
                name=repo.name,
                full_name=repo.full_name,
                description=repo.description or "No description provided",
                url=repo.html_url,
                language=repo.language or "Not specified",
                stars=repo.stargazers_count,
                forks=repo.forks_count,
                topics=repo.get_topics() or [],
                created_at=repo.created_at.isoformat(),
                updated_at=repo.updated_at.isoformat(),
                has_wiki=repo.has_wiki,
                default_branch=repo.default_branch
            )
        except Exception as e:
            self.warnings.append(f"Could not extract complete metadata: {str(e)}")
            # Return minimal metadata
            return RepositoryMetadata(
                name=getattr(repo, 'name', 'unknown'),
                full_name=getattr(repo, 'full_name', 'unknown/unknown'),
                url=getattr(repo, 'html_url', ''),
                description="Could not fetch metadata",
                language="Unknown",
                stars=0,
                forks=0,
                topics=[],
                created_at="",
                updated_at="",
                has_wiki=False,
                default_branch="main"
            )
    
    def _extract_readme(self, repo) -> Optional[ReadmeData]:
        """Extract README with size limits and encoding handling"""
        try:
            readme = repo.get_readme()
            
            # Check file size
            if readme.size > MAX_README_SIZE:
                self.warnings.append(
                    f"README too large ({readme.size / 1024 / 1024:.1f}MB). "
                    f"Truncating to {MAX_README_SIZE / 1024 / 1024}MB"
                )
                # Still try to fetch but warn user
            
            self._check_size_limit(readme.size)
            
            # Try to decode with multiple encodings
            content = None
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    content = readme.decoded_content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is None:
                self.warnings.append("Could not decode README. Skipping.")
                return None
            
            # Truncate if too large
            if len(content) > MAX_README_SIZE:
                content = content[:MAX_README_SIZE]
                self.warnings.append("README truncated due to size")
            
            # Parse sections with error handling
            try:
                sections = parse_markdown_sections(content)
            except Exception as e:
                self.warnings.append(f"Could not parse README sections: {str(e)}")
                sections = []
            
            return ReadmeData(
                filename=readme.name,
                path=readme.path,
                content=content,
                size=readme.size,
                sections=sections,
                word_count=count_words(content),
                line_count=count_lines(content)
            )
            
        except GithubException as e:
            if e.status == 404:
                self.warnings.append("No README file found")
            else:
                self.warnings.append(f"Could not access README: {str(e)}")
            return None
        except Exception as e:
            self.warnings.append(f"Error extracting README: {str(e)}")
            return None
    
    def _extract_doc_files(self, repo, max_files: int) -> List[DocumentationFile]:
        """Extract documentation files with comprehensive error handling"""
        doc_files = []
        folders = ['docs', 'documentation', 'doc', '.github']
        
        for folder in folders:
            if len(doc_files) >= max_files:
                self.warnings.append(
                    f"Reached max files limit ({max_files}). "
                    "Some documentation may not be extracted."
                )
                break
            
            try:
                self._check_timeout()
                contents = repo.get_contents(folder)
                folder_docs = self._process_contents(
                    repo, contents, max_files - len(doc_files)
                )
                doc_files.extend(folder_docs)
            except GithubException as e:
                if e.status != 404:  # Ignore "not found" errors
                    self.warnings.append(f"Could not access {folder}/: {str(e)}")
            except Exception as e:
                self.warnings.append(f"Error processing {folder}/: {str(e)}")
                continue
        
        return doc_files
    
    def _process_contents(self, repo, contents, remaining: int) -> List[DocumentationFile]:
        """Process folder contents with size and timeout checks"""
        docs = []
        
        if not isinstance(contents, list):
            contents = [contents]
        
        for content in contents:
            try:
                self._check_timeout()
                
                if len(docs) >= remaining:
                    break
                
                if content.type == 'dir':
                    # Recursively process subdirectory
                    try:
                        sub_contents = repo.get_contents(content.path)
                        sub_docs = self._process_contents(
                            repo, sub_contents, remaining - len(docs)
                        )
                        docs.extend(sub_docs)
                    except Exception as e:
                        self.warnings.append(
                            f"Could not process directory {content.path}: {str(e)}"
                        )
                
                elif content.type == 'file':
                    # Check file size before downloading
                    if content.size > MAX_FILE_SIZE:
                        self.warnings.append(
                            f"File too large, skipping: {content.path} "
                            f"({content.size / 1024 / 1024:.1f}MB)"
                        )
                        continue
                    
                    file_type = detect_file_type(content.name)
                    
                    if file_type != FileType.UNKNOWN:
                        try:
                            self._check_size_limit(content.size)
                            
                            # Try multiple encodings
                            file_content = None
                            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                                try:
                                    file_content = content.decoded_content.decode(encoding)
                                    break
                                except UnicodeDecodeError:
                                    continue
                            
                            if file_content is None:
                                self.warnings.append(
                                    f"Could not decode file: {content.path}"
                                )
                                continue
                            
                            doc_file = DocumentationFile(
                                filename=content.name,
                                path=content.path,
                                content=file_content,
                                size=content.size,
                                file_type=file_type.value,
                                word_count=count_words(file_content),
                                line_count=count_lines(file_content)
                            )
                            
                            # Parse sections for markdown
                            if file_type == FileType.MARKDOWN:
                                try:
                                    doc_file.sections = parse_markdown_sections(file_content)
                                except Exception as e:
                                    self.warnings.append(
                                        f"Could not parse sections in {content.path}: {str(e)}"
                                    )
                            
                            docs.append(doc_file)
                            
                        except Exception as e:
                            self.warnings.append(
                                f"Failed to read {content.path}: {str(e)}"
                            )
            
            except Exception as e:
                self.warnings.append(f"Error processing content: {str(e)}")
                continue
        
        return docs
    
    def _extract_code_docs(self, repo, max_files: int) -> List[CodeDocumentation]:
        """Extract code documentation with error handling"""
        code_docs = []
        source_dirs = ['src', 'lib', '']
        
        for directory in source_dirs:
            try:
                self._check_timeout()
                
                if len(code_docs) >= max_files:
                    break
                
                contents = repo.get_contents(directory) if directory else repo.get_contents('')
                
                if not isinstance(contents, list):
                    contents = [contents]
                
                for content in contents[:max_files]:
                    try:
                        if len(code_docs) >= max_files:
                            break
                        
                        if content.type == 'file':
                            # Size check
                            if content.size > MAX_FILE_SIZE:
                                continue
                            
                            file_type = detect_file_type(content.name)
                            
                            if file_type in [FileType.PYTHON, FileType.JAVASCRIPT, FileType.TYPESCRIPT]:
                                try:
                                    self._check_size_limit(content.size)
                                    
                                    # Decode with fallback
                                    code = None
                                    for encoding in ['utf-8', 'latin-1']:
                                        try:
                                            code = content.decoded_content.decode(encoding)
                                            break
                                        except UnicodeDecodeError:
                                            continue
                                    
                                    if code is None:
                                        continue
                                    
                                    # Extract docstrings
                                    if file_type == FileType.PYTHON:
                                        docstrings = extract_python_docstrings(code)
                                    else:
                                        docstrings = extract_jsdoc(code)
                                    
                                    if docstrings:
                                        code_docs.append(CodeDocumentation(
                                            file_path=content.path,
                                            file_type=file_type.value,
                                            docstrings=docstrings,
                                            size=content.size
                                        ))
                                        
                                except Exception:
                                    continue
                    except Exception:
                        continue
                        
            except Exception:
                continue
        
        return code_docs
    
    def _create_combined_markdown(
        self,
        metadata: RepositoryMetadata,
        readme: Optional[ReadmeData],
        doc_files: List[DocumentationFile]
    ) -> str:
        """Create combined markdown with size limits"""
        parts = []
        current_size = 0
        max_combined_size = 10 * 1024 * 1024  # 10MB limit
        
        # Header
        parts.append(f"# {metadata.name}")
        if metadata.description:
            parts.append(f"\n> {metadata.description}\n")
        
        parts.append(f"\n**Repository:** {metadata.url}")
        parts.append(f"**Language:** {metadata.language}")
        parts.append(f"**Stars:** ⭐ {metadata.stars}")
        parts.append("\n---\n")
        
        # README
        if readme:
            content = readme.content
            if current_size + len(content) > max_combined_size:
                content = content[:max_combined_size - current_size]
                self.warnings.append("Combined markdown truncated due to size")
            parts.append("\n## README\n")
            parts.append(content)
            current_size += len(content)
        
        # Documentation files
        if doc_files and current_size < max_combined_size:
            parts.append("\n\n## Additional Documentation\n")
            for doc in doc_files:
                if current_size >= max_combined_size:
                    self.warnings.append("Some documentation files omitted from combined markdown due to size")
                    break
                    
                content = doc.content
                if current_size + len(content) > max_combined_size:
                    content = content[:max_combined_size - current_size]
                
                parts.append(f"\n### 📄 {doc.filename}\n")
                parts.append(f"*Path: `{doc.path}`*\n")
                parts.append(content)
                parts.append("\n---\n")
                current_size += len(content)
        
        return '\n'.join(parts)
    
    def _calculate_stats(
        self,
        readme: Optional[ReadmeData],
        doc_files: List[DocumentationFile],
        code_docs: List[CodeDocumentation]
    ) -> Statistics:
        """Calculate statistics"""
        total_words = 0
        total_lines = 0
        
        if readme:
            total_words += readme.word_count
            total_lines += readme.line_count
        
        for doc in doc_files:
            total_words += doc.word_count
            total_lines += doc.line_count
        
        total_docstrings = sum(len(cd.docstrings) for cd in code_docs)
        
        return Statistics(
            has_readme=readme is not None,
            documentation_files_count=len(doc_files),
            code_files_with_docs=len(code_docs),
            total_words=total_words,
            total_lines=total_lines,
            total_docstrings=total_docstrings
        )
    
    def _determine_status(self) -> str:
        """Determine extraction status"""
        if self.errors:
            return ExtractionStatus.FAILED.value
        elif self.warnings:
            return ExtractionStatus.PARTIAL.value
        else:
            return ExtractionStatus.SUCCESS.value
    
    def _create_error_result(self, error: str) -> ExtractionResult:
        """Create detailed error result"""
        return ExtractionResult(
            status=ExtractionStatus.FAILED.value,
            metadata=RepositoryMetadata(
                name="",
                full_name="",
                url="",
                description="Extraction failed",
                language="",
                stars=0,
                forks=0,
                topics=[],
                created_at="",
                updated_at="",
                has_wiki=False,
                default_branch=""
            ),
            errors=[error] + self.errors,
            warnings=self.warnings
        )