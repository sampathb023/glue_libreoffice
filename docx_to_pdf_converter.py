#!/usr/bin/env python3
"""
AWS Glue DOCX to PDF Converter

This script downloads a sample.docx file from S3, converts it to PDF using LibreOffice,
stores the PDF in /tmp/pdf_glue folder, zips the entire folder, and uploads to S3.

Usage in AWS Glue:
    python3 docx_to_pdf_converter.py sample_s3_uri output_s3_uri

Example:
    python3 docx_to_pdf_converter.py "s3://bucket/input/sample.docx" "s3://bucket/output/pdf_glue.zip"
"""

import os
import sys
import subprocess
import zipfile
import boto3
import logging
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class DocxToPdfConverter:
    """Downloads sample.docx from S3, converts to PDF, stores in /tmp/pdf_glue, and zips the folder."""
    
    def __init__(self, s3_client=None):
        """Initialize the converter with optional S3 client."""
        self.s3_client = s3_client or boto3.client('s3')
        self.pdf_glue_dir = Path('/tmp/pdf_glue')
        self.temp_dir = Path('/tmp/glue_conversion')
        self.libreoffice_path = '/opt/libreoffice7.6/program/soffice'
        
        # Create directories
        self.pdf_glue_dir.mkdir(exist_ok=True)
        self.temp_dir.mkdir(exist_ok=True)
        logger.info(f"Using PDF storage directory: {self.pdf_glue_dir}")
        logger.info(f"Using temp directory: {self.temp_dir}")
    
    def download_from_s3(self, s3_uri: str, local_path: Path) -> bool:
        """Download file from S3 to local path."""
        try:
            parsed_uri = urlparse(s3_uri)
            bucket = parsed_uri.netloc
            key = parsed_uri.path.lstrip('/')
            
            logger.info(f"Downloading {s3_uri} to {local_path}")
            self.s3_client.download_file(bucket, key, str(local_path))
            return True
        except Exception as e:
            logger.error(f"Failed to download {s3_uri}: {str(e)}")
            return False
    
    def upload_to_s3(self, local_path: Path, s3_uri: str) -> bool:
        """Upload file from local path to S3."""
        try:
            parsed_uri = urlparse(s3_uri)
            bucket = parsed_uri.netloc
            key = parsed_uri.path.lstrip('/')
            
            logger.info(f"Uploading {local_path} to {s3_uri}")
            self.s3_client.upload_file(str(local_path), bucket, key)
            return True
        except Exception as e:
            logger.error(f"Failed to upload {local_path}: {str(e)}")
            return False
    
    def convert_docx_to_pdf(self, docx_path: Path, output_dir: Path) -> Optional[Path]:
        """Convert DOCX file to PDF using LibreOffice."""
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # LibreOffice command for headless conversion
            command = [
                self.libreoffice_path,
                "--headless",
                "--convert-to", "pdf",
                "--outdir", str(output_dir),
                str(docx_path)
            ]
            
            logger.info(f"Converting {docx_path.name} to PDF")
            
            # Set environment variables for LibreOffice
            env = os.environ.copy()
            env['HOME'] = '/tmp'
            env['FONTCONFIG_FILE'] = '/etc/fonts/fonts.conf'
            
            # Run conversion
            result = subprocess.run(
                command, 
                capture_output=True, 
                text=True, 
                check=True, 
                env=env,
                timeout=300  # 5 minute timeout
            )
            
            # Check if PDF was created
            pdf_name = docx_path.stem + '.pdf'
            pdf_path = output_dir / pdf_name
            
            if pdf_path.exists():
                logger.info(f"Successfully converted to {pdf_path}")
                return pdf_path
            else:
                logger.error(f"PDF file not found at expected location: {pdf_path}")
                return None
                
        except subprocess.TimeoutExpired:
            logger.error(f"Conversion timed out for {docx_path}")
            return None
        except subprocess.CalledProcessError as e:
            logger.error(f"LibreOffice conversion failed for {docx_path}: {e}")
            logger.error(f"Stdout: {e.stdout}")
            logger.error(f"Stderr: {e.stderr}")
            return None
        except Exception as e:
            logger.error(f"Error converting {docx_path}: {str(e)}")
            return None
    
    def zip_pdf_glue_folder(self, zip_path: Path) -> bool:
        """Create a zip file containing the entire pdf_glue folder."""
        try:
            logger.info(f"Creating zip file {zip_path} from {self.pdf_glue_dir}")
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Walk through the pdf_glue directory and add all files
                for root, dirs, files in os.walk(self.pdf_glue_dir):
                    for file in files:
                        file_path = Path(root) / file
                        # Create relative path within the zip (maintaining folder structure)
                        arcname = file_path.relative_to(self.pdf_glue_dir.parent)
                        zipf.write(file_path, arcname)
                        logger.info(f"Added {arcname} to zip")
            
            logger.info(f"Successfully created zip file: {zip_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating zip file: {str(e)}")
            return False
    
    def process_sample_docx(self, sample_s3_uri: str, output_s3_uri: str) -> bool:
        """Main processing function: download sample.docx, convert to PDF, store in pdf_glue, zip folder, and upload."""
        try:
            logger.info(f"Processing sample DOCX file: {sample_s3_uri}")
            
            # Download sample.docx from S3 to temp directory
            sample_docx = self.temp_dir / 'sample.docx'
            if not self.download_from_s3(sample_s3_uri, sample_docx):
                logger.error(f"Failed to download sample file: {sample_s3_uri}")
                return False
            
            # Convert DOCX to PDF and store in pdf_glue directory
            pdf_file = self.convert_docx_to_pdf(sample_docx, self.pdf_glue_dir)
            if not pdf_file:
                logger.error("Failed to convert sample.docx to PDF")
                return False
            
            logger.info(f"PDF stored in pdf_glue directory: {pdf_file}")
            
            # Create zip file of the entire pdf_glue folder
            zip_file = self.temp_dir / 'pdf_glue.zip'
            if not self.zip_pdf_glue_folder(zip_file):
                logger.error("Failed to create zip file of pdf_glue folder")
                return False
            
            # Upload zip to S3
            if not self.upload_to_s3(zip_file, output_s3_uri):
                logger.error("Failed to upload zip file to S3")
                return False
            
            logger.info(f"Successfully processed sample.docx and uploaded pdf_glue.zip to {output_s3_uri}")
            return True
            
        except Exception as e:
            logger.error(f"Error in processing: {str(e)}")
            return False
        finally:
            # Cleanup temporary files (but keep pdf_glue directory)
            self.cleanup_temp()
    
    def cleanup_temp(self):
        """Clean up temporary files (but keep pdf_glue directory)."""
        try:
            import shutil
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("Cleaned up temporary files")
        except Exception as e:
            logger.warning(f"Error during cleanup: {str(e)}")
    
    def cleanup(self):
        """Clean up all files including pdf_glue directory."""
        try:
            import shutil
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
            if self.pdf_glue_dir.exists():
                shutil.rmtree(self.pdf_glue_dir)
            logger.info("Cleaned up all temporary files")
        except Exception as e:
            logger.warning(f"Error during cleanup: {str(e)}")

def main():
    """Main function for command line usage."""
    if len(sys.argv) != 3:
        print("Usage: python3 docx_to_pdf_converter.py <sample_s3_uri> <output_s3_uri>")
        print("Example: python3 docx_to_pdf_converter.py 's3://bucket/input/sample.docx' 's3://bucket/output/pdf_glue.zip'")
        sys.exit(1)
    
    sample_s3_uri = sys.argv[1]
    output_s3_uri = sys.argv[2]
    
    logger.info("Starting sample DOCX to PDF conversion")
    logger.info(f"Sample file: {sample_s3_uri}")
    logger.info(f"Output zip: {output_s3_uri}")
    
    try:
        # Initialize the converter
        converter = DocxToPdfConverter()
        
        # Process the sample file
        success = converter.process_sample_docx(sample_s3_uri, output_s3_uri)
        
        if success:
            logger.info("✅ Successfully processed sample.docx and uploaded pdf_glue.zip to S3")
            sys.exit(0)
        else:
            logger.error("❌ Failed to process sample file")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"❌ Error in main processing: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
