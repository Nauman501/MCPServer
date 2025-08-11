import os
import io
import json
import time
import uuid
import shutil
import logging
import threading
from PIL import Image
from collections import defaultdict, deque
from queue import Queue, Full
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import fitz
from flask import Flask, request, jsonify, render_template, send_file
from werkzeug.utils import secure_filename
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from PyPDF2 import PdfWriter, PdfReader
from pylibdmtx.pylibdmtx import encode
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from logger import LoggerSingleton

from config import Config
from modules.pdf_utils import (
    extract_barcodes_from_pdf,
    parse_patient_info,
    detect_categories,
    get_child_filename
)

from elasticLayer import search_patient
from elasticLayer import status_update,add_filesdata, update_filesdata
app = Flask(__name__)

# ========== CONFIGURATION ==========
UPLOAD_FOLDER = Config.get('UPLOAD_FOLDER', '../storage')
TEMP_FOLDER = Config.get('TEMP_FOLDER', '../storage/temp')
ALLOWED_EXTENSIONS = set(Config.get('ALLOWED_EXTENSIONS', 'pdf').split(','))
app.config['MAX_CONTENT_LENGTH'] = int(Config.get('MAX_CONTENT_LENGTH', 10 * 1024 * 1024))
MAX_WORKERS = int(Config.get('MAX_WORKERS',2))
executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
task_queue = Queue(maxsize=1000)
lock = threading.Lock()


# Rate limiting
request_log = defaultdict(lambda: deque(maxlen=1000))
blocked_until = {}
RATE_LIMIT_THRESHOLD = int(Config.get('RATE_LIMIT_THRESHOLD', 800))
RATE_LIMIT_WINDOW = int(Config.get('RATE_LIMIT_WINDOW', 10))
BLOCK_DURATION = int(Config.get('BLOCK_DURATION', 10))

# ========== LOGGING SETUP ==========
logger = LoggerSingleton.get_logger()
logger.info('Application startup')

# ========== UTILS ==========

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_client_ip():
    if request.headers.getlist("X-Forwarded-For"):
        return request.headers.getlist("X-Forwarded-For")[0].split(',')[0]
    return request.remote_addr or 'unknown'

def get_user_folder():
    return os.path.join(UPLOAD_FOLDER)

def extract_barcodes_with_retries(pdf_path, retries=3, delay=0.5, first_page=False):
    for attempt in range(retries):
        try:
            barcodes = extract_barcodes_from_pdf(pdf_path, first_page=first_page)
            if barcodes:
                logger.info(f"Barcode extraction succeeded for {pdf_path} on attempt {attempt+1}")
                return barcodes
        except Exception as e:
            logger.warning(f"Barcode extraction attempt {attempt+1} failed for {pdf_path}: {e}")
        time.sleep(delay)
    logger.error(f"Barcode extraction failed after {retries} attempts for {pdf_path}", error=True)
    return []

def save_pdf(file_bytes, filename, folder):
    os.makedirs(folder, exist_ok=True)
    try:
        file_path = os.path.join(folder, filename)
        with open(file_path, 'wb') as f:
            f.write(file_bytes)
            f.flush()
            os.fsync(f.fileno())
        # Validate PDF
        try:
            PdfReader(file_path)
        except Exception as e:
            logger.error(f'[ERROR] PDF validation failed for {file_path}: {e}', error=True)
            return None
        logger.info(f'PDF saved and validated: {file_path}')
        return file_path
    except Exception as e:
        logger.error(f'[ERROR] Failed to save PDF {filename}: {e}', error=True)
        return None


def generate_pdf_thumbnail(split_path, thumb_folder, split_filename, size=(300, 400)):
    # Open PDF and render first page
    category_pdf = fitz.open(split_path)
    page = category_pdf[0]
    pix = page.get_pixmap(dpi=200)  # Higher DPI gives sharper thumbnail

    # Convert to image
    img_bytes = pix.tobytes("png")
    image = Image.open(io.BytesIO(img_bytes))

    # Resize to fixed thumbnail size
    image = image.resize(size, Image.LANCZOS)

    # Save thumbnail
    thumb_path = os.path.join(thumb_folder, split_filename.replace('.pdf', '.png'))
    image.save(thumb_path, format='PNG')

def pdf_splitter(patient_folder, patient_pdf_path):
    cat_folder = os.path.join(patient_folder, 'categories')
    thumb_folder = os.path.join(patient_folder, 'thumbnails')
    os.makedirs(cat_folder, exist_ok=True)
    os.makedirs(thumb_folder, exist_ok=True)
    barcode_pages = extract_barcodes_from_pdf(patient_pdf_path)
    if not barcode_pages:
        return
    patient_info = parse_patient_info(barcode_pages[0][1])
    if not patient_info:
        return
    categories = detect_categories(barcode_pages)
    if len(categories)==0:
        logger.error(f'No categories detected in PDF for {patient_pdf_path}', error=True)
        return False, len(categories), []
    reader = PdfReader(patient_pdf_path)

    if categories and categories[-1]['category'] == "endfile":
        #remove category if it is the last one
        categories.pop()
    
    if categories and categories[-1]['end_page'] is None:
        categories[-1]['end_page'] = len(reader.pages)
    
    category_list = []
    for idx, cat in enumerate(categories):
        start_page = cat['start_page']
        end_page = cat['end_page']
        category_name = cat['category']
        if end_page-start_page > 0:
            start_page+=1
        else:
            continue
        split_filename = get_child_filename(patient_info['patientUUID'], category_name)
        split_path = os.path.join(cat_folder, split_filename)
        writer = PdfWriter()
        for page_num in range(start_page, end_page):
            writer.add_page(reader.pages[page_num])
        with open(split_path, 'wb') as f:
            writer.write(f)
        # Create thumbnail for first page of category PDF
        try:
            generate_pdf_thumbnail(split_path, thumb_folder, split_filename)
        except Exception as e:
            logger.error(f"Failed to create thumbnail for {split_filename}: {e}", error=True)
        category_obj = {
            "categorieName": category_name,
            "fileName": split_filename.replace('.pdf', ''),
            "pageNo": f"{start_page}-{end_page-1}",
            "sequenceNo": idx+1
        }
        category_list.append(category_obj)
    logger.info(f'Split PDF saved to {cat_folder}, len(categories): {len(categories)}')
    return True, len(categories), category_list

def process_first_page_of_pdf(file_bytes, filename):
    logger.info(f"Processing PDF: {filename}")
    temp_folder = os.path.join(TEMP_FOLDER, str(uuid.uuid4()))
    os.makedirs(temp_folder, exist_ok=True)
    temp_path = save_pdf(file_bytes, filename, temp_folder)
    if temp_path is None:
        logger.error(f'Could not save or validate PDF for {filename}', error=True)
        return
    barcode_pages = extract_barcodes_with_retries(temp_path, retries=3, delay=0.5, first_page=True)
    
    if not barcode_pages:
        logger.error(f'No barcodes found in First page of PDF for {filename}', error=True)
        # os.remove(temp_path)
        return
    patient_info = parse_patient_info(barcode_pages[0][1])

    
    if not patient_info or not patient_info.get('patientUUID'):
        logger.error(f'Invalid Tittle page {filename}', error=True)
        # os.remove(temp_path)
        return
    # print("yes")
    # Add timeout to search_patient call and fix patientUUID assignment
    
    patientUUID = patient_info['patientUUID']
    isPatientAvailable, patientData = search_patient({"patientUUID":patientUUID})

    if isPatientAvailable is None or isPatientAvailable == 0:
        logger.error(f'Patient UUID {patientUUID} not found in ELASTIC_API for {filename}', error=True)
        # os.remove(temp_path)
        return
    # print("no")
    patientUUID = patient_info['patientUUID']
    patient_folder = ""
    if patientUUID=="":
        logger.error(f'Tittle Barcode missing for {filename}: {e}', error=True)
        return
    status_update(
        patientUUID=patientUUID,
        status='Splitting Started',
        statusCode=30,
        startedAt= datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )
    patient_folder = os.path.join(get_user_folder(), f"{patientUUID}")

    add_filesdata(
        patientUUID=patient_info.get("patientUUID", None ),
        name=patientData.get("name", None ),
        surName=patientData.get("surName", None ),
        folderPath=patient_folder,
        parentFile=filename.replace('.pdf', ''),
        splittedFiles=0
    )
    
    try:
        # print("patient_folder : ",patient_folder)
        if os.path.exists(patient_folder):
            shutil.rmtree(patient_folder)
        os.makedirs(patient_folder, exist_ok=True)
        final_path = os.path.join(patient_folder, filename)
        os.rename(temp_path, final_path)
    except Exception as e:
        logger.error(f'Failed to move PDF to patient folder for {filename}: {e}', error=True)
        return
    
    try:
        is_splited, categories, category_list  = pdf_splitter(patient_folder, final_path)

        if categories == 0:
            status_update(
            patientUUID=patient_info.get("patientUUID", None ),
            status='Wait for approval',
            statusCode=40,
            error_message="No categories detected",
            splittedCategories=0
        )
        
        else:
            status_update(
            patientUUID=patient_info.get("patientUUID", None ),
            status='Waiting for approval',
            statusCode=40,
            error_message="",
            splittedCategories=categories
            )
            logger.info(f'status_update called for {patientUUID} with status "waiting for approval"')
            update_filesdata(
                patientUUID=patient_info.get("patientUUID", None ),
                splittedFiles=category_list,
                splittedCategories=categories,
            )
            logger.info(f"category_list: updated")
        
        # print(category_list)
        logger.info(f'status_update called for {patientUUID} with status "waiting for approval"')
        if not is_splited:
            return
        logger.info(f'Completed processing PDF: {filename}')
    
        shutil.rmtree(temp_folder, ignore_errors=True)
    except Exception as e:
        status_update(
            patientUUID=patientUUID,
            status='error',
            statusCode=0,
            error_message="Splitting failed"
        )
        logger.error(f'PDF splitting failed for {filename}: {e}')
        return
    shutil.rmtree(temp_folder, ignore_errors=True)
    

# ========== BACKGROUND DISPATCHER ==========

def dispatcher_loop():
    while True:
        try:
            func, args = task_queue.get()
            logger.info(f'Dispatching task: {func.__name__} with args: {args[1] if len(args) > 1 else args[0]}')
            executor.submit(func, *args)
        except Exception as e:
            logger.error(f"Dispatcher error: {str(e)}")
        finally:
            task_queue.task_done()

threading.Thread(target=dispatcher_loop, daemon=True).start()

# ========== RATE LIMITING ==========

@app.before_request
def enforce_rate_limit():
    ip = get_client_ip()
    now = time.time()
    if ip in blocked_until and now < blocked_until[ip]:
        return jsonify({"error": "Rate limit exceeded", "retry_after": int(blocked_until[ip] - now)}), 429
    log = request_log[ip]
    log.append(now)
    recent = [t for t in log if now - t <= RATE_LIMIT_WINDOW]
    if len(recent) > RATE_LIMIT_THRESHOLD:
        blocked_until[ip] = now + BLOCK_DURATION
        return jsonify({"error": "Too many requests - temporarily blocked", "block_duration": BLOCK_DURATION}), 429

# ========== ROUTES ==========

@app.route('/ping', methods=['GET', "POST"])
def home():
    return jsonify({'message': 'Server is live'}), 200

@app.route('/upload')
def upload_page():
    return render_template('upload.html')

@app.route('/uploadpdf', methods=['POST'])
def upload_pdf():

    userName = request.form.get('username', None)
    if 'file' not in request.files:
        logger.warning('Upload attempt missing file')
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if file.filename == '':
        logger.warning('Upload attempt with empty filename')
        return jsonify({'error': 'Empty filename'}), 400
    if not allowed_file(file.filename):
        logger.warning('Upload attempt with invalid file type')
        return jsonify({'error': 'Invalid file type'}), 400
    ip = get_client_ip()
    file_bytes = file.read()
    filename = secure_filename(file.filename)
    try:
        task_queue.put_nowait((process_first_page_of_pdf, (file_bytes, filename)))
        logger.info(f'Queued upload for {filename}')
    except Full:
        logger.warning('Upload rejected: queue full')
        return jsonify({'error': 'Server busy. Please try again later.'}), 429
    return jsonify({'message': 'Upload scheduled', 'filename': filename}), 202

# ========== MAIN ==========

if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(host='0.0.0.0',port=5000, threaded=True)
