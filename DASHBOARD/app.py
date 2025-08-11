import os
import io
import json
import uuid
from datetime import datetime, timedelta
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, render_template, send_file
from PIL import Image
from flask import Flask, request, jsonify, render_template, send_file
from PIL import Image
from pylibdmtx.pylibdmtx import encode
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from config import Config
from statusESlayer import add_status_es, update_status_es, search_status_es
from patientESLayer import search_patients_es, add_patient_es, update_patient_es
from filesDataESLayer import add_file_es, update_file_es, search_files_es
from es_logging import logger
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
app = Flask(__name__)

# ========== CONFIGURATION ==========

# Global storage path configuration
Main_storage_path = Config.get("MAIN_STORAGE_PATH", '../../storage')

# ========== STATUS CODE MAPPING ==========
STATUS_CODE_MAPPING = Config.get("STATUS_CODE_MAPPING", {
    0: "Error",
    10: "Barcode Generated",
    20: "Splitting queue",
    30: "Splitting started",
    40: "Waiting for approval",
    50: "Approved",
    60: "Rejected",
    70: "Waiting For S3 Upload",
    80: "Completed"
})
STATUS_NAME_TO_CODE = {v: k for k, v in STATUS_CODE_MAPPING.items()}

# API for frontend dropdown
@app.route('/getStatusOptions', methods=['GET'])
def get_status_options():
    """
    Get available status options for dropdowns
    """
    try:
        status_options = [
            {'code': code, 'name': name}
            for code, name in STATUS_CODE_MAPPING.items()
        ]
        status_options.sort(key=lambda x: x['code'])
        return jsonify({
            'status': 'success',
            'statuses': status_options
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== GENDER MAPPING ==========
GENDER_MAPPING = Config.get("GENDER_MAPPING", {
    'F': 'Female',
    'M': 'Male',
    'U': 'Other Gender',
    'I': 'Indeterminate',
    'TFM': 'Transgender (surgical) female to male',
    'TMF': 'Transgender (surgical) male to female',
    'X': 'Not Stated',
    'O': 'Another Gender'
})

# Create reverse mapping for lookup
GENDER_NAME_TO_CODE = {name: code for code, name in GENDER_MAPPING.items()}

def get_gender_code(gender_input):
    """
    Get gender code from either code or name input
    """
    print(GENDER_MAPPING)
    if not gender_input:
        return None

    gender_input = str(gender_input).strip()

    # If it's already a valid code, return it
    if gender_input in GENDER_MAPPING:
        return gender_input

    # If it's a name, convert to code
    if gender_input in GENDER_NAME_TO_CODE:
        return GENDER_NAME_TO_CODE[gender_input]

    # Handle legacy values
    legacy_mapping = {
        'Male': 'M',
        'Female': 'F',
        'Other': 'U'
    }

    if gender_input in legacy_mapping:
        return legacy_mapping[gender_input]

    return None

def get_gender_name(gender_code):
    """
    Get gender name from gender code
    """
    if not gender_code:
        return None

    return GENDER_MAPPING.get(str(gender_code).strip(), None)

# ========== UTILITIES ==========


def construct_parent_pdf_path(patient_uuid, parent_file):
    """
    Construct the full path for parent PDF file
    Args:
        patient_uuid (str): Patient UUID for folder structure
        parent_file (str): Parent file name without extension
    Returns:
        str: Full path to parent PDF file
    """
    return os.path.join(Main_storage_path, patient_uuid, f"{parent_file}.pdf")

def construct_split_pdf_path(patient_uuid, file_name):
    """
    Construct the full path for split PDF file
    Args:
        patient_uuid (str): Patient UUID for folder structure
        file_name (str): File name without extension
    Returns:
        str: Full path to split PDF file
    """
    return os.path.join(Main_storage_path, patient_uuid, "categories", f"{file_name}.pdf")

def construct_thumbnail_path(patient_uuid, file_name):
    """
    Construct the full path for thumbnail image
    Args:
        patient_uuid (str): Patient UUID for folder structure
        file_name (str): File name without extension
    Returns:
        str: Full path to thumbnail PNG file
    """
    return os.path.join(Main_storage_path, patient_uuid, "thumbnails", f"{file_name}.png")

def get_file_paths_for_entry(filesdata_entry):
    """
    Get all file paths for a filesdata entry
    Args:
        filesdata_entry (dict): Filesdata entry
    Returns:
        dict: Dictionary containing all file paths
    """
    folder_path = filesdata_entry.get('folderPath', '.\\storage')
    parent_file = filesdata_entry.get('parentFile', '')

    result = {
        'folderPath': folder_path,
        'parentPdfPath': construct_parent_pdf_path(folder_path, parent_file),
        'splitFiles': []
    }

    for split_file in filesdata_entry.get('splittedFiles', []):
        file_name = split_file.get('fileName', '')
        category_name = split_file.get('categorieName', '')

        split_file_info = {
            'categorieName': category_name,
            'fileName': file_name,
            'pageNo': split_file.get('pageNo', ''),
            'sequenceNo': split_file.get('sequenceNo', 0),
            'pdfPath': construct_split_pdf_path(folder_path, file_name),
            'thumbnailPath': construct_thumbnail_path(folder_path, file_name)
        }
        result['splitFiles'].append(split_file_info)

    return result

# ========== ROUTES ==========

@app.route('/')
def home():
    return render_template('search_patient.html', active_tab='search')

@app.route('/searchPatient', methods=['POST'])
def search_patients():
    search_criteria = request.get_json()
    if not search_criteria:
        return jsonify({"message": "payload needed"}), 400

    patientUUID = search_criteria.get('patientUUID', '').strip()
    name = search_criteria.get('name', '').strip()
    surname = search_criteria.get('surName', '').strip()
    dateOfBirth = search_criteria.get('dateOfBirth', '').strip()
    genderCode = search_criteria.get('genderCode', '').strip()
    page = int(search_criteria.get('page', 1))
    per_page = int(search_criteria.get('per_page', 20))

    gender_search = genderCode
    if gender_search:
        gender_search = get_gender_code(gender_search) or gender_search
    gender_search = get_gender_name(gender_search)

    if not any([name, surname, dateOfBirth, gender_search, patientUUID]):
        return jsonify({"message": "At least one search field is required"}), 400

    # Use new paginated search
    result = search_patients_es(
        patientUUID=patientUUID,
        name=name,
        surName=surname,
        dateOfBirth=dateOfBirth,
        genderName=gender_search,
        page=page,
        per_page=per_page,
        sort_by_updated_time=True
    )
    logger.info('Patient search API called', module='app', extra={'endpoint': '/searchPatient'})
    return jsonify(result)

@app.route('/addPatient', methods=['POST'])
def add_patient():
    try:
        data = request.get_json()
        # Support both old and new gender fields
        required = ['name', 'surName', 'dateOfBirth']
        gender_field = data.get('genderCode') or data.get('genderID')

        for field in required:
            if not data.get(field) or not data.get(field).strip():
                return jsonify({'error': f'{field} is required'}), 400

        if not gender_field or not str(gender_field).strip():
            return jsonify({'error': 'Gender is required'}), 400

        # Check for exact match based on all 4 fields
        name = data.get('name').strip()
        surName = data.get('surName').strip()
        dateOfBirth = data.get('dateOfBirth').strip()

        # Handle gender - convert to code and get name
        gender_code = get_gender_code(gender_field)
        if not gender_code:
            return jsonify({'error': 'Invalid gender value'}), 400

        gender_name = get_gender_name(gender_code)

        # Example usage in your API:
        success, message = add_patient_es(
            name=name,
            surName=surName,
            dateOfBirth=dateOfBirth,
            genderCode=gender_code,
            genderName=gender_name,
            isMigrated=False
        )
        if not success:
            logger.warning('Add patient API failed', module='app', extra={'endpoint': '/addPatient', 'reason': message})
            return jsonify({'error': message}), 409 if "exists" in message else 500
        logger.info('Add patient API success', module='app', extra={'endpoint': '/addPatient'})
        return jsonify({'status': message}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/getGenderOptions', methods=['GET'])
def get_gender_options():
    """
    Get available gender options for dropdowns
    """
    try:
        gender_options = [
            {'code': code, 'name': name}
            for code, name in GENDER_MAPPING.items()
        ]

        # Sort by name for better UX
        gender_options.sort(key=lambda x: x['name'])

        return jsonify({
            'status': 'success',
            'genders': gender_options
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/updatePatientCategories', methods=['POST'])
def update_patient_categories():
    try:
        data = request.get_json()
        if not data or 'patientUUID' not in data:
            return jsonify({'error': 'patientUUID is required'}), 400

        patientUUID_val = data.get('patientUUID')
        actual_categories = data.get('actualCategories', '')

        try:
            cat_num = int(actual_categories)
        except:
            return jsonify({'error': 'ActualCategories must be a valid intiger 1-999'}), 400
        # Validate actualCategories if provided
        if actual_categories and actual_categories.strip():
            try:
                cat_num = int(actual_categories)
                if cat_num < 1 or cat_num > 999:
                    return jsonify({'error': 'ActualCategories must be between 1 and 999'}), 400
            except ValueError:
                return jsonify({'error': 'ActualCategories must be a valid number'}), 400

        # Update patient.json
        is_patient_updated, message = update_patient_es(patientUUID=patientUUID_val, actualCategories=cat_num)
        if not is_patient_updated:
            logger.warning('Update patient categories API failed', module='app', extra={'endpoint': '/updatePatientCategories', 'reason': message})
            return jsonify({'error': 'Patient not found'}), 404
        is_status_updated, msg = update_status_es(patientUUID=patientUUID_val, actualCategories=cat_num)
        logger.info('Update patient categories API success', module='app', extra={'endpoint': '/updatePatientCategories'})
        return jsonify({'status': 'ActualCategories updated successfully'}), 200


        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/generateBarcode', methods=['POST'])
def generate_barcode():
    try:
        data = request.get_json()
        patientUUID_val = data.get('patientUUID')
        name = data.get('name')
        surname = data.get('surName')
        dob = data.get('dateOfBirth')
        actual_category = data.get('actualCategory')
        genderCode = data.get('genderCode', "")
        genderName = data.get('genderName', "")

        if not all([patientUUID_val, name, surname, dob, actual_category, genderCode, genderName]):
            return jsonify({'error': 'Missing required fields including actualCategory'}), 400

        # Validate actualCategory is a positive integer
        try:
            actual_category = int(actual_category)
            if actual_category <= 0:
                return jsonify({'error': 'actualCategory must be a positive number'}), 400
        except (ValueError, TypeError):
            return jsonify({'error': 'actualCategory must be a valid number'}), 400

        # Create or update status entry using the new function
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        is_updated, _ = add_status_es(
            patientUUID=patientUUID_val,
            name=name,
            surName=surname,
            dateOfBirth=dob,
            genderCode=genderCode,
            genderName=genderName,
            status='Barcode Generated',
            error_message="",
            statusCode=10,
            isMigrated=False,
            actualCategories=actual_category,
            startedAt=now_str,
            completedAt=now_str
        )

        if not is_updated:
            logger.error('Barcode generation failed (status update)', module='app', extra={'endpoint': '/generateBarcode'})
            return jsonify({'error': 'Barcode Servie is not available'}), 500

        # Generate barcode
        encoded = encode(patientUUID_val.encode('utf-8'))
        image = Image.frombytes('RGB', (encoded.width, encoded.height), encoded.pixels)
        image = image.resize((150, 150))

        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=A4)

        c.drawInlineImage(image=image, x=225, y=500, width=150, height=150)
        c.setFont("Helvetica", 14)
        c.drawCentredString(300, 480, f"Name: {name} {surname}")
        c.drawCentredString(300, 460, f"Date of Birth: {dob}")
        c.drawCentredString(300, 440, f"Categories: {actual_category}")
        # c.drawCentredString(300, 420, f"patientUUID: {patientUUID_val}")
        c.showPage()
        c.save()
        buffer.seek(0)

        return send_file(buffer, as_attachment=False, download_name=f'{name}_barcode.pdf', mimetype='application/pdf')

    except Exception as e:
        return jsonify({'error': "Barcode Service is not available"}), 500
        # return jsonify({'error': "str(e)"}), 500

# ========== APPROVE/REJECT STATUS API ========== 

@app.route('/approveStatus', methods=['POST'])
def approve_status():
    """
    Approve or reject a status for a patient. Only allowed if current status is 'waiting for approval'.
    Payload: {"patientUUID": ..., "action": "approved"|"rejected"}
    """
    try:
        data = request.get_json()
        patientUUID = data.get('patientUUID')
        action = data.get('action')
        statusCode = data.get("statusCode", None)
        if not patientUUID or action not in ['approved', 'rejected']:
            logger.warning('Approve status API bad request', module='app', extra={'endpoint': '/approveStatus'})
            return jsonify({'error': 'patientUUID and valid action (approved/rejected) required'}), 400

        # Fetch current status from ES

        result = search_status_es(patientUUID=patientUUID)
        print("\n\n",result)
        print("yes")
        print("\n\n",result[0])
        entry = result[0][0]['_source'] if result else None

        print("yes2")
        if not entry:
            logger.warning('Approve status API not found', module='app', extra={'endpoint': '/approveStatus'})
            return jsonify({'error': 'Status not found for this patient'}), 404

        current_status = entry.get('status', '').lower()
        # current_statusCode = (entry.get('statusCode', None)

        if current_status != 'waiting for approval':
            logger.warning('Approve status API wrong status', module='app', extra={'endpoint': '/approveStatus', 'current_status': current_status})
            return jsonify({'error': 'Status must be "waiting for approval" to approve/reject'}), 400

        print("yes")
        # Update status in ES
        if statusCode is None:
            new_code = STATUS_NAME_TO_CODE[action.capitalize()]
            
        if new_code == 50 and action.capitalize()=="Approved":
            new_code = 70
            action= STATUS_CODE_MAPPING[new_code]
        update_fields = {'status': action.capitalize(), "statusCode": new_code} # 'Approved' or 'Rejected'
        success, message = update_status_es(patientUUID, **update_fields)
        if success:
            logger.info('Approve status API success', module='app', extra={'endpoint': '/approveStatus', 'action': action})
            return jsonify({'status': "sucess"}), 200
        else:
            logger.error('Approve status API failed', module='app', extra={'endpoint': '/approveStatus', 'action': action, 'reason': message})
            return jsonify({'error': message}), 500
    except Exception as e:
        return jsonify({'error': f'Error processing approval: {str(e)}'}), 500


@app.route('/status', methods=['POST'])
def get_statuses():
    search_criteria = request.get_json()
    if not search_criteria:
        # If no payload, return first page with default pagination
        search_criteria = {}

    # Updated search filters - removed patientUUID, added patient info
    name_search = search_criteria.get('name', "").strip()
    surname_search = search_criteria.get('surName', "").strip()
    dob_search = search_criteria.get('dateOfBirth', "").strip()
    gender_search = search_criteria.get('genderName', "").strip()
    status = search_criteria.get('status', "").strip()
    page = int(search_criteria.get('page', 1))
    per_page = int(search_criteria.get('per_page', 15))  # Default to 15 records


    statuses, msg = search_status_es(
        name=name_search,
        surName=surname_search,
        dateOfBirth= dob_search,  # Use dob_search directly
        from_=page,
        status=status,
        size=per_page
    )
    logger.info('Status search API called', module='app', extra={'endpoint': '/status'})
    if not statuses:
        return jsonify({"statuses": [], "total": 0, "page": page, "per_page": per_page, "total_pages": 0, "message": msg}), 200
    # Extract patient data from hits
    patients = [hit['_source'] for hit in statuses]
    total = status[0]['total']['value'] if status and 'total' in status[0] else len(patients)
    return jsonify({"statuses": patients, "total": total, "page": page, "per_page": per_page, "total_pages": (total + per_page - 1) // per_page})

    

# ========== STATUS UPDATE FUNCTIONS ==========

@app.route('/addStatus', methods=['POST'])
def add_status():
    data = request.get_json()
    required = ['patientUUID', 'name', 'surName', 'dateOfBirth', 'genderCode', 'genderName', 'status']
    for field in required:
        if not data.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    required.append('statusCode')  # Add statusCode to required fields
    status = data['status']
    statusCode = int(data['statusCode'])
    expected_status = STATUS_CODE_MAPPING.get(statusCode)
    if expected_status and expected_status != status:
        status = expected_status  # Use expected status if there's a mismatch
    success, message = add_status_es(
        patientUUID=data['patientUUID'],
        name=data['name'],
        surName=data['surName'],
        dateOfBirth=data['dateOfBirth'],
        genderCode=data['genderCode'],
        genderName=data['genderName'],
        status=status,
        statusCode=statusCode,
        actualCategories=data.get('actualCategories'),
        splittedCategories=data.get('splittedCategories'),
        startedAt=data.get('startedAt'),
        completedAt=data.get('completedAt'),
        error_message=data.get('error_message')
    )
    if success:
        return jsonify({'status': message}), 200
    else:
        return jsonify({'error': message}), 500

@app.route('/updateStatus', methods=['POST'])
def update_status():
    data = request.get_json()
    patientUUID = data.get('patientUUID')
    if not patientUUID:
        return jsonify({'error': 'patientUUID is required'}), 400
    update_fields = {k: v for k, v in data.items() if k != 'patientUUID'}

    if(update_fields.get('statusCode',None) is not None):
        update_fields["status"] = STATUS_CODE_MAPPING.get(update_fields['statusCode'])
        
       
    success, message = update_status_es(patientUUID, **update_fields)
    if success:
        return jsonify({'status': message}), 200
    else:
        return jsonify({'error': message}), 404 if 'not found' in message.lower() else 500

@app.route('/statusTab')
def status_tab():
    return render_template('status_search.html', active_tab='status')

@app.route('/download-category-barcode')
def download_category_barcode():
    """Serve the category barcode PDF for viewing in browser"""
    try:
        pdf_path = os.path.join('static', 'files', 'Codes and Categories on Single Page for Printing.pdf')
        if os.path.exists(pdf_path):
            return send_file(
                pdf_path,
                mimetype='application/pdf',
                as_attachment=False,  # Display in browser instead of downloading
                download_name='Category_Barcode.pdf'
            )
        else:
            return jsonify({'error': 'Category barcode PDF not found'}), 404
    except Exception as e:
        return jsonify({'error': f'Error serving PDF: {str(e)}'}), 500


# ========== FILESDATA API ROUTES ===========

@app.route('/filesdata', methods=['POST'])
def add_filesdata():
    """
    Add a new filesdata entry to Elasticsearch
    """
    try:
        data = request.get_json()
        required = ['patientUUID', 'name', 'surName', 'folderPath', 'parentFile']
        for field in required:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        success, message = add_file_es(
            patientUUID=data['patientUUID'],
            name=data['name'],
            surName=data['surName'],
            folderPath=data['folderPath'],
            parentFile=data['parentFile'],
            splittedCategories=data.get('splittedCategories'),
            splittedFiles=data.get('splittedFiles')
        )
        if success:
            logger.info('Add filesdata API success', module='app', extra={'endpoint': '/filesdata'})
            return jsonify({'status': message}), 200
        else:
            logger.error('Add filesdata API failed', module='app', extra={'endpoint': '/filesdata', 'reason': message})
            return jsonify({'error': message}), 500
    except Exception as e:
        return jsonify({'error': f'Error adding filesdata: {str(e)}'}), 500


@app.route('/filesdata/update', methods=['POST'])
def update_filesdata():
    """
    Update an existing filesdata entry in Elasticsearch
    Expects patientUUID in the JSON body, not in the URL.
    """
    try:
        data = request.get_json()
        patientUUID_val = data.get('patientUUID')
        if not data or not patientUUID_val:
            return jsonify({'error': 'Payload with patientUUID required'}), 400
        update_fields = {k: v for k, v in data.items() if k != 'patientUUID'}
        
        if not update_fields:
            return jsonify({'error': 'No fields to update'}), 400
        success, message = update_file_es(patientUUID_val, **update_fields)
        if success:
            logger.info('Update filesdata API success', module='app', extra={'endpoint': '/filesdata/update'})
            return jsonify({'status': message}), 200
        else:
            logger.error('Update filesdata API failed', module='app', extra={'endpoint': '/filesdata/update', 'reason': message})
            return jsonify({'error': message}), 404 if 'not found' in message.lower() else 500
    except Exception as e:
        return jsonify({'error': f'Error updating filesdata: {str(e)}'}), 500

@app.route('/filesdata/<patientUUID_val>', methods=['GET'])
def get_filesdata(patientUUID_val):
    """
    Get filesdata for a specific patient from Elasticsearch
    """
    try:
        result = search_files_es(patientUUID=patientUUID_val)
        if not result:
            logger.warning('Get filesdata API not found', module='app', extra={'endpoint': '/filesdata/<patientUUID>'})
            return jsonify({'error': 'Filesdata not found for this patient'}), 404
        # result is a list of ES hits
        entry = result[0]['_source'] if result else None
        if not entry:
            logger.warning('Get filesdata API not found', module='app', extra={'endpoint': '/filesdata/<patientUUID>'})
            return jsonify({'error': 'Filesdata not found for this patient'}), 404
        response_data = entry.copy()
        response_data.pop('folderPath', None)
        logger.info('Get filesdata API success', module='app', extra={'endpoint': '/filesdata/<patientUUID>'})
        return jsonify({
            'status': 'success',
            'data': response_data
        }), 200
    except Exception as e:
        return jsonify({'error': f'Error retrieving filesdata: {str(e)}'}), 500

# ========== UNIFIED FILE SERVING API ==========

@app.route('/files/serve', methods=['POST', 'GET'])
def serve_file():
    """
    Unified file serving endpoint for all file types
    Supports both POST (JSON body) and GET (URL parameters) methods

    POST Expected payload:
    {
        "patientUUID": "string",
        "fileType": "parent|split|thumbnail",
        "fileName": "string" (optional, required for split/thumbnail)
    }

    GET Expected parameters:
    ?patientUUID=string&fileType=parent|split|thumbnail&fileName=string
    """
    try:
        # Handle both POST and GET requests
        if request.method == 'POST':
            data = request.get_json()
            if not data:
                return jsonify({'error': 'JSON payload required'}), 400

            patient_uuid = data.get('patientUUID')
            file_type = data.get('fileType')
            file_name = data.get('fileName')
        else:  # GET request
            patient_uuid = request.args.get('patientUUID')
            file_type = request.args.get('fileType')
            file_name = request.args.get('fileName')

        # Validate required fields
        if not patient_uuid:
            return jsonify({'error': 'patientUUID is required'}), 400

        if not file_type or file_type not in ['parent', 'split', 'thumbnail']:
            return jsonify({'error': 'fileType must be one of: parent, split, thumbnail'}), 400

        # fileName is required for split and thumbnail files
        if file_type in ['split', 'thumbnail'] and not file_name:
            return jsonify({'error': f'fileName is required for {file_type} files'}), 400

        # Use single helper function to get document
        return get_document(patient_uuid, file_type, file_name)

    except Exception as e:
        return jsonify({'error': f'Error serving file: {str(e)}'}), 500

def get_document(patient_uuid, file_type, file_name=None):
    """
    Single helper function that returns documents based on file type
    Args:
        patient_uuid (str): Patient UUID
        file_type (str): Type of file (parent, split, thumbnail)
        file_name (str): File name (required for split/thumbnail)
    Returns:
        Flask response with file or error
    """
    try:
        # Use Elasticsearch for parent file lookup
        if file_type == 'parent':
            result = search_files_es(patientUUID=patient_uuid)
            entry = result[0]['_source'] if result else None
            parent_file = entry.get('parentFile', '') if entry else None
            if not parent_file:
                return jsonify({'error': 'No data available'}), 404
            file_path = construct_parent_pdf_path(patient_uuid, parent_file)
            download_name = f"{parent_file}.pdf"
            mimetype = 'application/pdf'

        elif file_type == 'split':
            file_path = construct_split_pdf_path(patient_uuid, file_name)
            download_name = f"{file_name}.pdf"
            mimetype = 'application/pdf'

        elif file_type == 'thumbnail':
            file_path = construct_thumbnail_path(patient_uuid, file_name)
            download_name = f"{file_name}.png"
            mimetype = 'image/png'
            print(f"DEBUG: Looking for thumbnail at path: {file_path}")
            print(f"DEBUG: Patient UUID: {patient_uuid}")
            print(f"DEBUG: File name: {file_name}")
            print(f"DEBUG: Main storage path: {Main_storage_path}")
            print(f"DEBUG: Constructed path: {file_path}")
            print(f"DEBUG: File exists: {os.path.exists(file_path)}")

        # Check if file exists
        if not os.path.exists(file_path):
            print(f"DEBUG: File not found at path: {file_path}")
            print(f"DEBUG: Current working directory: {os.getcwd()}")
            print(f"DEBUG: Absolute path: {os.path.abspath(file_path)}")
            return jsonify({'error': 'No data available'}), 404

        # Serve the file
        return send_file(
            file_path,
            as_attachment=False,
            download_name=download_name,
            mimetype=mimetype
        )

    except Exception as ex:
        print(f"DEBUG: Exception in get_document: {str(ex)}")
        return jsonify({'error': 'No data available'}), 404



# ========== MAIN ==========
if __name__ == '__main__':
    app.run(host='0.0.0.0',port = 8080)
