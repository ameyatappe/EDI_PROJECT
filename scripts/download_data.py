import os
import zipfile
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

def extract_and_cleanup_zips(data_dir):
    """Scans for .zip files in the given directory, extracts them, and deletes the zip files."""
    if not os.path.exists(data_dir):
        logging.warning(f"Directory '{data_dir}' does not exist.")
        return

    extracted_count = 0
    error_count = 0

    for filename in os.listdir(data_dir):
        if filename.lower().endswith(".zip"):
            filepath = os.path.join(data_dir, filename)
            logging.info(f"Found zip file: {filename}. Extracting...")
            
            try:
                with zipfile.ZipFile(filepath, 'r') as zip_ref:
                    zip_ref.extractall(data_dir)
                logging.info(f"Successfully extracted {filename}.")
                
                # Delete the original zip file
                os.remove(filepath)
                logging.info(f"Deleted original zip file: {filename}")
                extracted_count += 1
            except zipfile.BadZipFile:
                logging.error(f"Failed to extract {filename}: Bad zip file.")
                error_count += 1
            except Exception as e:
                logging.error(f"Failed to extract {filename}: {e}")
                error_count += 1
                
    logging.info(f"Finished processing. Extracted: {extracted_count}, Errors: {error_count}")

if __name__ == "__main__":
    # Determine the absolute path to data_raw
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    data_raw_dir = os.path.join(project_root, 'data_raw')
    
    extract_and_cleanup_zips(data_raw_dir)
