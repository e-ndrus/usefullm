#!/usr/bin/env python3
"""
AWS Kendra Record Cleanup Script

This script searches for and deletes all records containing a specified search term from an AWS Kendra index. It runs in a loop until no more records with the search term are found.

Usage:
    python kendra_cleanup.py <index_id> <search_term>
    python kendra_cleanup.py <index_id> "multiple word search term"
"""

import boto3
import time
import logging
import re
import argparse
import sys
from typing import List, Dict, Any, Optional
from botocore.exceptions import ClientError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class KendraRecordCleanup:
    def __init__(self, index_id: str, search_term: str, region: str = 'us-east-1'):
        """
        Initialize the Kendra cleanup utility.
        
        Args:
            index_id: The AWS Kendra index ID
            search_term: The term to search for and delete
            region: AWS region (default: us-east-1)
        """
        self.index_id = index_id
        self.search_term = search_term
        self.kendra_client = boto3.client('kendra', region_name=region)
        self.total_deleted = 0
        self.total_verified = 0
        self.total_skipped = 0
        
    def search_records(self, page_size: int = 10) -> List[Dict[str, Any]]:
        """
        Search for records containing the specified search term.
        
        Args:
            page_size: Number of results to return per page
            
        Returns:
            List of search result items containing document IDs
        """
        try:
            response = self.kendra_client.query(
                IndexId=self.index_id,
                QueryText=self.search_term,
                PageSize=page_size
            )
            
            results = []
            
            # Get document results
            if 'ResultItems' in response:
                for item in response['ResultItems']:
                    if item.get('Type') == 'DOCUMENT':
                        results.append({
                            'DocumentId': item.get('DocumentId'),
                            'Title': item.get('DocumentTitle', {}).get('Text', 'Unknown'),
                            'Type': item.get('Type'),
                            'Excerpt': item.get('DocumentExcerpt', {}).get('Text', ''),
                            'URI': item.get('DocumentURI', '')
                        })
            
            logger.info(f"Found {len(results)} document records from Kendra query")
            return results
            
        except ClientError as e:
            logger.error(f"Error searching Kendra index: {e}")
            return []
    
    def verify_content(self, document_record: Dict[str, Any]) -> bool:
        """
        Verify if the document actually contains the search term.
        
        Args:
            document_record: Dictionary containing document information
            
        Returns:
            True if search term is found in the document content, False otherwise
        """
        # Create regex pattern for the search term (handle multi-word terms)
        escaped_term = re.escape(self.search_term)
        # For multi-word terms, replace spaces with flexible whitespace matching
        flexible_term = escaped_term.replace(r'\ ', r'\s+')
        search_pattern = re.compile(flexible_term, re.IGNORECASE)
        
        # Check title
        title = document_record.get('Title', '')
        if search_pattern.search(title):
            logger.info(f"'{self.search_term}' found in title: {title}")
            return True
        
        # Check excerpt
        excerpt = document_record.get('Excerpt', '')
        if search_pattern.search(excerpt):
            logger.info(f"'{self.search_term}' found in excerpt for document {document_record.get('DocumentId')}")
            return True
        
        # Try to retrieve full document content
        try:
            response = self.kendra_client.retrieve(
                IndexId=self.index_id,
                QueryText=f"document_id:{document_record.get('DocumentId')}"
            )
            
            if 'ResultItems' in response:
                for item in response['ResultItems']:
                    content = item.get('Content', '')
                    if search_pattern.search(content):
                        logger.info(f"'{self.search_term}' found in full content for document {document_record.get('DocumentId')}")
                        return True
                        
        except ClientError as e:
            logger.warning(f"Could not retrieve full content for document {document_record.get('DocumentId')}: {e}")
        
        # If we can't verify from available content, be conservative and skip
        logger.warning(f"Could not verify '{self.search_term}' presence in document {document_record.get('DocumentId')}. Skipping for safety.")
        return False
    
    def filter_verified_documents(self, documents: List[Dict[str, Any]]) -> List[str]:
        """
        Filter documents to only include those that actually contain the search term.
        
        Args:
            documents: List of document records from search
            
        Returns:
            List of document IDs that are verified to contain the search term
        """
        verified_doc_ids = []
        
        for doc in documents:
            doc_id = doc.get('DocumentId')
            if not doc_id:
                continue
                
            logger.info(f"Verifying content for document: {doc_id}")
            
            if self.verify_content(doc):
                verified_doc_ids.append(doc_id)
                self.total_verified += 1
                logger.info(f"✓ Document {doc_id} verified to contain '{self.search_term}'")
            else:
                self.total_skipped += 1
                logger.info(f"✗ Document {doc_id} does not contain '{self.search_term}' - skipping")
        
        logger.info(f"Verified {len(verified_doc_ids)} out of {len(documents)} documents contain '{self.search_term}'")
        return verified_doc_ids
    
    def delete_documents(self, document_ids: List[str]) -> bool:
        """
        Delete documents from the Kendra index.
        
        Args:
            document_ids: List of document IDs to delete
            
        Returns:
            True if deletion was successful, False otherwise
        """
        if not document_ids:
            return True
            
        try:
            # Kendra batch_delete_document expects a list of documents with DataSourceId
            # Since we're deleting by document ID, we need to use the stop_data_source_sync_jobs
            # and then batch_delete_document approach, but for direct document deletion,
            # we'll use the document ID approach
            
            logger.info(f"Attempting to delete {len(document_ids)} documents...")
            
            # Delete documents one by one as batch operations may require data source info
            success_count = 0
            for doc_id in document_ids:
                try:
                    # Note: Direct document deletion from Kendra index requires the document
                    # to be deleted via the data source it was ingested from, or using
                    # the batch_delete_document with proper DataSourceId
                    
                    # For this script, we'll attempt to delete using batch_delete_document
                    # This may require knowing the data source ID
                    response = self.kendra_client.batch_delete_document(
                        IndexId=self.index_id,
                        DocumentIdList=[doc_id]
                    )
                    
                    if response.get('FailedDocuments'):
                        for failed in response['FailedDocuments']:
                            logger.warning(f"Failed to delete document {failed['Id']}: {failed['ErrorMessage']}")
                    else:
                        success_count += 1
                        logger.info(f"Successfully queued document {doc_id} for deletion")
                        
                except ClientError as e:
                    error_code = e.response['Error']['Code']
                    if error_code == 'ValidationException':
                        logger.warning(f"Document {doc_id} may require data source context for deletion")
                    else:
                        logger.error(f"Error deleting document {doc_id}: {e}")
                
                # Add small delay between deletions
                time.sleep(0.1)
            
            self.total_deleted += success_count
            logger.info(f"Successfully processed {success_count} documents for deletion")
            return success_count > 0
            
        except ClientError as e:
            logger.error(f"Error in batch delete operation: {e}")
            return False
    
    def wait_for_sync(self, wait_time: int = 30):
        """
        Wait for index synchronization after deletions.
        
        Args:
            wait_time: Time to wait in seconds
        """
        logger.info(f"Waiting {wait_time} seconds for index synchronization...")
        time.sleep(wait_time)
    
    def run_cleanup(self, max_iterations: int = 50, batch_size: int = 10):
        """
        Run the main cleanup loop.
        
        Args:
            max_iterations: Maximum number of iterations to prevent infinite loops
            batch_size: Number of documents to process per batch
        """
        logger.info(f"Starting cleanup for search term '{self.search_term}' in Kendra index: {self.index_id}")
        
        iteration = 0
        while iteration < max_iterations:
            iteration += 1
            logger.info(f"=== Cleanup iteration {iteration} ===")
            
            # Search for records containing the search term
            search_records = self.search_records(page_size=batch_size)
            
            if not search_records:
                logger.info("No more search results found. Cleanup complete!")
                break
            
            # Verify documents actually contain the search term before deletion
            verified_doc_ids = self.filter_verified_documents(search_records)
            
            if not verified_doc_ids:
                logger.info(f"No documents verified to contain '{self.search_term}'. Cleanup complete!")
                break
            
            # Log what we're about to delete
            logger.info(f"Documents verified for deletion ({len(verified_doc_ids)}):")
            for doc_id in verified_doc_ids:
                # Find the corresponding record for logging
                record = next((r for r in search_records if r['DocumentId'] == doc_id), {})
                logger.info(f"  - ID: {doc_id}, Title: {record.get('Title', 'Unknown')}")
            
            # Delete the verified documents
            deletion_success = self.delete_documents(verified_doc_ids)
            
            if not deletion_success:
                logger.warning("Deletion operation failed or no documents were deleted")
                
            # Wait for index to sync
            self.wait_for_sync()
        
        if iteration >= max_iterations:
            logger.warning(f"Reached maximum iterations ({max_iterations}). Some records may still exist.")
        
        logger.info(f"Cleanup completed. Summary:")
        logger.info(f"  - Documents verified to contain '{self.search_term}': {self.total_verified}")
        logger.info(f"  - Documents skipped (no '{self.search_term}' found): {self.total_skipped}")
        logger.info(f"  - Documents processed for deletion: {self.total_deleted}")

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Delete records containing specified search term from AWS Kendra index",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python kendra_cleanup.py "210ffd26-ecd6-41a8-ace7-819bc9348285" "Ambetter"
  python kendra_cleanup.py <index_id> "multiple word search term"
  python kendra_cleanup.py <index_id> "company name" --region us-west-2
        """
    )
    
    parser.add_argument(
        'index_id',
        help='AWS Kendra index ID to clean up'
    )
    
    parser.add_argument(
        'search_term',
        help='Search term to find and delete (can be multiple words)'
    )
    
    parser.add_argument(
        '--region',
        default='us-east-1',
        help='AWS region (default: us-east-1)'
    )
    
    parser.add_argument(
        '--max-iterations',
        type=int,
        default=50,
        help='Maximum iterations to prevent infinite loops (default: 50)'
    )
    
    parser.add_argument(
        '--batch-size',
        type=int,
        default=10,
        help='Number of documents to process per batch (default: 10)'
    )
    
    return parser.parse_args()

def main():
    """Main execution function."""
    args = parse_arguments()
    
    logger.info(f"Starting cleanup with parameters:")
    logger.info(f"  Index ID: {args.index_id}")
    logger.info(f"  Search term: '{args.search_term}'")
    logger.info(f"  Region: {args.region}")
    logger.info(f"  Max iterations: {args.max_iterations}")
    logger.info(f"  Batch size: {args.batch_size}")
    
    try:
        # Initialize cleanup utility
        cleanup = KendraRecordCleanup(
            index_id=args.index_id,
            search_term=args.search_term,
            region=args.region
        )
        
        # Run the cleanup process
        cleanup.run_cleanup(
            max_iterations=args.max_iterations,
            batch_size=args.batch_size
        )
        
    except Exception as e:
        logger.error(f"Unexpected error during cleanup: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())