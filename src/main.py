"""
Main Actor entry point
"""
import asyncio
import os
import logging

from apify import Actor
from .extractor import GitHubExtractor


async def main():
    """Main Actor function"""
    async with Actor:
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(message)s'
        )
        
        # Get input
        actor_input = await Actor.get_input() or {}
        Actor.log.info("Actor started!")
        
        # Validate input - support both formats
        source = actor_input.get('source', {})
        
        # Support direct URL format too
        if not source and actor_input.get('url'):
            source = {
                'url': actor_input.get('url'),
                'githubToken': actor_input.get('githubToken')
            }
            actor_input['source'] = source
        
        if not source.get('url'):
            await Actor.fail('Error: GitHub URL is required in source.url')
            return
        
        # Get options - support both formats
        options = actor_input.get('options', {})
        if not options and 'maxFiles' in actor_input:
            options = {
                'maxFiles': actor_input.get('maxFiles', 100),
                'extractCodeDocs': actor_input.get('extractCodeDocs', True)
            }
        
        max_files = options.get('maxFiles', 100)
        extract_code_docs = options.get('extractCodeDocs', True)
        
        # Get GitHub token
        github_token = source.get('githubToken') or os.getenv('GITHUB_TOKEN')
        
        # Log configuration
        Actor.log.info(f"🚀 Configuration:")
        Actor.log.info(f"   Repository: {source['url']}")
        Actor.log.info(f"   Max files: {max_files}")
        Actor.log.info(f"   Extract code docs: {extract_code_docs}")
        Actor.log.info(f"   Using token: {'Yes' if github_token else 'No'}")
        
        # Initialize extractor
        extractor = GitHubExtractor(token=github_token)
        
        try:
            # Extract documentation
            Actor.log.info("📚 Starting extraction...")
            
            result = await extractor.extract(
                repo_url=source['url'],
                max_files=max_files,
                include_code_docs=extract_code_docs
            )
            
            # Convert to dict for storage
            result_dict = result.model_dump()
            
            # Save to dataset
            await Actor.push_data(result_dict)
            
            # Log results
            Actor.log.info("="*50)
            if result.status == "success":
                Actor.log.info("✅ Extraction completed successfully!")
            elif result.status == "partial_success":
                Actor.log.info("⚠️  Extraction completed with warnings")
            else:
                Actor.log.info("❌ Extraction failed")
            
            Actor.log.info("="*50)
            
            # Log statistics
            stats = result.statistics
            Actor.log.info("📊 Statistics:")
            Actor.log.info(f"   README found: {'✓' if stats.has_readme else '✗'}")
            Actor.log.info(f"   Documentation files: {stats.documentation_files_count}")
            Actor.log.info(f"   Code files with docs: {stats.code_files_with_docs}")
            Actor.log.info(f"   Total words: {stats.total_words:,}")
            Actor.log.info(f"   Total docstrings: {stats.total_docstrings}")
            
            # Log warnings
            if result.warnings:
                Actor.log.info("="*50)
                Actor.log.info(f"⚠️  Warnings ({len(result.warnings)}):")
                for i, warning in enumerate(result.warnings[:5], 1):
                    Actor.log.info(f"   {i}. {warning}")
                if len(result.warnings) > 5:
                    Actor.log.info(f"   ... and {len(result.warnings) - 5} more")
            
            # Log errors
            if result.errors:
                Actor.log.info("="*50)
                Actor.log.info(f"❌ Errors ({len(result.errors)}):")
                for i, error in enumerate(result.errors, 1):
                    Actor.log.info(f"   {i}. {error}")
            
            Actor.log.info("="*50)
            Actor.log.info("✅ Actor finished!")
            
        except Exception as e:
            error_msg = f"Fatal error: {str(e)}"
            Actor.log.error(error_msg)
            await Actor.fail(error_msg)


if __name__ == '__main__':
    asyncio.run(main())