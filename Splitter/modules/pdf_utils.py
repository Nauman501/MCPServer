import fitz
from PyPDF2 import PdfReader
from PIL import Image
import io
from pylibdmtx.pylibdmtx import decode as dmtx_decode
from datetime import datetime
import logging
# Setup logger for this module (same as app.py)
from logger import LoggerSingleton
logger = LoggerSingleton.get_logger()

def extract_barcodes_from_pdf(pdf_path, dpi=60, timeout=60, first_page=False):
    """
    Extracts barcodes from all pages of the PDF, or just the first page if first_page=True.
    Returns a list of (page_index, barcode_data) in order.
    Stops at 'File ENDS' barcode (case-insensitive, ignoring spaces).
    """
    if(first_page):
        dpi = 100
        timeout = 100
    doc = fitz.open(pdf_path)
    barcode_pages = []

    pages_to_check = [0] if first_page else range(len(doc))
    for i in pages_to_check:
        page = doc[i]
        pix = page.get_pixmap(dpi=dpi)
        img_bytes = pix.tobytes("png")
        image = Image.open(io.BytesIO(img_bytes)).convert('L')
        dmtx_barcodes = dmtx_decode(image, timeout=timeout, max_count=1)
        for barcode in dmtx_barcodes:
            barcode_data = barcode.data.decode('utf-8')
            # Stop if barcode is 'File ENDS'
            if barcode_data.strip().replace(' ', '').lower() == 'fileends':
                return barcode_pages
            barcode_pages.append((i, barcode_data))
        if first_page:
            break
    return barcode_pages

def parse_patient_info(barcode_str):
    """
    Parse patient info from the first page barcode string.
    Returns a dict with chat_number, patient_name, date_of_birth or None if invalid.
    """
    import uuid
    barcode_str = barcode_str.strip()
    logger.info(f"Parsing patient info from barcode: {barcode_str}")
    # Check if barcode_str is a valid UUID v4
    try:
        val = uuid.UUID(barcode_str)
        print(val, barcode_str)
        return {
                'patientUUID': barcode_str
            }
        
    except Exception:
        logger.error(f"Invalid UUID format: {barcode_str}", error=True)
        return None
    # If not UUID, fallback to previous logic
    
def detect_categories(barcode_pages):
    """
    Given a list of (page_index, barcode_data),
    returns a list of dicts: [{
        'category': category_name,
        'start_page': start_page,
        'end_page': end_page
    }, ...]
    Skips the first page (patient info), stops at 'File ENDS',
    and ensures each category appears only once.
    """
    categories = []
    seen = set()
    for idx, (page_index, barcode_data) in enumerate(barcode_pages):
        # Skip first page (patient info)
        if idx == 0:
            continue
        # Stop at 'File ENDS' (should not be present, but just in case)
        cleaned = barcode_data.strip().replace(' ', '').lower()
        if cleaned in ('fileend', 'fileends'):
            categories.append({'category': "endfile", 'start_page': page_index})
            break

        category_name = barcode_data.strip()
        if category_name in seen:
            continue  # Only one file per category
        seen.add(category_name)
        categories.append({'category': category_name, 'start_page': page_index})
    # Set end_page for each category
    for i in range(len(categories)):
        if i + 1 < len(categories):
            categories[i]['end_page'] = categories[i+1]['start_page']
        else:
            categories[i]['end_page'] = None  # To be set by caller (e.g., total pages)
    print(f"Detected categories: {categories}")
    return categories
    

def get_child_filename(patientUUID, category_name):

    safe_category = category_name.replace('/', '_').replace('\\', '_').replace(' ', '')
    timestamp = datetime.now().strftime('%d%m%Y%H%M')
    return f"{safe_category}_{timestamp}_{patientUUID}.pdf"