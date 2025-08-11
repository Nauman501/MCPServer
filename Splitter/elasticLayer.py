from ESConnection import es_client
import requests
from config import Config
from logger import LoggerSingleton
from datetime import datetime
from elasticsearch.exceptions import NotFoundError
logger = LoggerSingleton.get_logger()
PATIENT_INDEX = Config.get('PATIENT_INDEX', 'pdf_patients')

# Index name for status documents
STATUS_INDEX = Config.get('STATUS_INDEX', 'pdf_status')
# Status code mapping (should be defined in your config or here)
STATUS_CODE_MAPPING = Config.get('STATUS_CODE_MAPPING', {})

# Gender mapping and helpers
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
GENDER_NAME_TO_CODE = {name: code for code, name in GENDER_MAPPING.items()}

def get_gender_code(gender_input):
    if not gender_input:
        return None
    gender_input = str(gender_input).strip()
    if gender_input in GENDER_MAPPING:
        return gender_input
    if gender_input in GENDER_NAME_TO_CODE:
        return GENDER_NAME_TO_CODE[gender_input]
    legacy_mapping = {'Male': 'M', 'Female': 'F', 'Other': 'U'}
    if gender_input in legacy_mapping:
        return legacy_mapping[gender_input]
    return None

def get_gender_name(gender_code):
    if not gender_code:
        return None
    return GENDER_MAPPING.get(str(gender_code).strip(), None)

# Patient index name


def search_patients_es(patientUUID=None, name=None, surName=None, dateOfBirth=None, genderName=None, page=1, per_page=20, sort_by_updated_time=True, sort_by_name=False):
    """
    Search patients in Elasticsearch index using dynamic filters.
    Returns paginated results and metadata for API responses.
    """
    es = es_client
    must_clauses = []
    must_clauses.append({"term": {"isActive": True}})
    must_clauses.append({"term": {"isDeleted": False}})
    if patientUUID not in [None, ""]:
        must_clauses.append({"term": {"patientUUID": patientUUID}})
    if name not in [None, ""]:
        must_clauses.append({"query_string": {"default_field": "name", "query": f"*{name}*"}})
    if surName not in [None, ""]:
        must_clauses.append({"query_string": {"default_field": "surName", "query": f"*{surName}*"}})
    if dateOfBirth not in [None, ""]:
        must_clauses.append({"term": {"dateOfBirth": dateOfBirth}})
    if genderName not in [None, ""]:
        must_clauses.append({"term": {"genderName": genderName}})
    query = {
        "query": {
            "bool": {
                "must": must_clauses
            }
        }
    }
    if sort_by_name:
        query['sort'] = [{"name.keyword_ci": {"order": "asc"}}]
    if sort_by_updated_time:
        query['sort'] = [{"updatedAt": {"order": "desc"}}]
    from_ = max(page - 1, 0) * per_page
    query['from'] = from_
    query['size'] = per_page

    try:
        result = es.search(index=PATIENT_INDEX, body=query)
       
        hits = result['hits']['hits']
        total = result['hits']['total']['value'] if 'total' in result['hits'] else len(hits)
        total_pages = (total + per_page - 1) // per_page
        used_filters = [k for k, v in {'patientUUID': patientUUID, 'name': name, 'surName': surName, 'dateOfBirth': dateOfBirth, 'genderName': genderName}.items() if v]
       
        logger.debug('Patient search', module='patientESLayer', extra={'filters_used': used_filters})
        
        return {
            "patients": [hit['_source'] for hit in hits],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages
        }
    except Exception as e:
        logger.error(f"Elasticsearch search error: {e}", module='patientESLayer', extra={'filters': {'patientUUID': patientUUID, 'name': name, 'surName': surName}}, error=True)
        return {
            "patients": [],
            "total": 0,
            "page": page,
            "per_page": per_page,
            "total_pages": 0
        }

# Function to replace the /searchPatient API logic
def search_patient(search_criteria):
    """
    Implements the /searchPatient API logic as a function, not an API endpoint.
    Accepts a dict of search criteria and returns a dict with patients, total, page, per_page, total_pages.
    """
    try:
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
            return 0,{
                "patients": [],
                "total": 0,
                "page": page,
                "per_page": per_page,
                "total_pages": 0,
                "message": "At least one search field is required"
            }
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
        logger.info('Patient search function called', module='elasticLayer', extra={'function': 'search_patient_search'})
        
        return len(result["patients"]),result
    except Exception as e:
        logger.error(f"Exception in search_patient: {e}", module='elasticLayer', error=True)
        return None,{
            "patients": [],
            "total": 0,
            "page": 1,
            "per_page": 20,
            "total_pages": 0,
            "message": str(e)
        }



def search_status_es(patientUUID=None, name=None, surName=None, dateOfBirth=None, genderName=None, statusCode=None, status=None, from_=1, size=15, sort_by_updated_time=True, sort_by_name=False):
    """
    Search status records in Elasticsearch index using specific filters.
    Only non-empty parameters are included in the search.
    If no filters are provided, return documents paginated and sorted by updatedAt descending.
    """
    es = es_client
    must_clauses = []
    # Always filter for active and not deleted
    must_clauses.append({"term": {"isActive": True}})
    must_clauses.append({"term": {"isDeleted": False}})

    if patientUUID not in [None, ""]:
        must_clauses.append({"term": {"patientUUID": patientUUID}})
    if status not in [None, ""]:
        must_clauses.append({"term": {"status": status}})
    if name not in [None, ""]:
        must_clauses.append({"query_string": {"default_field": "name", "query": f"*{name}*"}})
    if surName not in [None, ""]:
        must_clauses.append({"query_string": {"default_field": "surName", "query": f"*{surName}*"}})
    if dateOfBirth not in [None, ""]:
        must_clauses.append({"term": {"dateOfBirth": dateOfBirth}})
    if genderName not in [None, ""]:
        must_clauses.append({"term": {"genderName": genderName}})
    if statusCode is not None:
        must_clauses.append({"term": {"statusCode": statusCode}})

    query = {
        "query": {
            "bool": {
                "must": must_clauses
            }
        }
    }

    from_val = max(from_ - 1, 0) * size
    if sort_by_updated_time:
        query['sort'] = [{"updatedAt": {"order": "desc"}}]
    if sort_by_name:
        query['sort'] = [{"name.keyword_ci": {"order": "asc"}}]
    query['from'] = from_val
    query['size'] = size
    try:
        result = es.search(index=STATUS_INDEX, body=query)
        used_filters = [k for k, v in {'patientUUID': patientUUID, 'name': name, 'surName': surName, 'dateOfBirth': dateOfBirth, 'genderName': genderName, 'statusCode': statusCode, 'status': status}.items() if v]
        logger.debug('Status search', module='statusESlayer', extra={'filters_used': used_filters})
        return result['hits']['hits'], result
    except Exception as e:
        logger.error(f"Elasticsearch search error: {e}", module='statusESlayer', extra={'filters': {'patientUUID': patientUUID, 'name': name, 'surName': surName}}, error=True)
        return [], str(e)

# Function to replace the /status API logic
def status_search(search_criteria):
    """
    Implements the /status API logic as a function, not an API endpoint.
    Accepts a dict of search criteria and returns a dict with statuses, total, page, per_page, total_pages, and message.
    """
    try:
        name_search = search_criteria.get('name', "").strip()
        surname_search = search_criteria.get('surName', "").strip()
        dob_search = search_criteria.get('dateOfBirth', "").strip()
        gender_search = search_criteria.get('genderName', "").strip()
        status = search_criteria.get('status', "").strip()
        page = int(search_criteria.get('page', 1))
        per_page = int(search_criteria.get('per_page', 15))

        statuses, msg = search_status_es(
            name=name_search,
            surName=surname_search,
            dateOfBirth=dob_search,
            genderName=gender_search,
            status=status,
            from_=page,
            size=per_page
        )
        logger.info('Status search function called', module='elasticLayer', extra={'function': 'status_search'})
        if not statuses or isinstance(msg, str):
            return {
                "statuses": [],
                "total": 0,
                "page": page,
                "per_page": per_page,
                "total_pages": 0,
                "message": msg if isinstance(msg, str) else "No results"
            }
        patients = [hit['_source'] for hit in statuses]
        total = msg['hits']['total']['value'] if 'hits' in msg and 'total' in msg['hits'] and 'value' in msg['hits']['total'] else len(patients)
        return {
            "statuses": patients,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page,
            "message": "success"
        }
    except Exception as e:
        logger.error(f"Exception in status_search: {e}", module='elasticLayer', error=True)
        return {
            "statuses": [],
            "total": 0,
            "page": 1,
            "per_page": 15,
            "total_pages": 0,
            "message": str(e)
        }



# def search_patient(patientUUID):
#     """
#     Calls the ELASTIC_API '/searchPatient' endpoint with patientUUID.
#     Returns True if response status is 200 and data.total == 1, else False.
#     """
#     url = f"{ELASTIC_API}/searchPatient"
#     payload = {"patientUUID": patientUUID}
#     logger.info(f"Calling ELASTIC_API /searchPatient for patientUUID: {patientUUID}")
#     try:
#         response = requests.post(url, json=payload)
#         logger.info(f"ELASTIC_API response status: {response.status_code}")
#         if response.status_code == 200:
#             data = response.json()
#             logger.info(f"ELASTIC_API response data: {data}")
#             if data.get('total') == 1:
#                 logger.info(f"Patient found for UUID: {patientUUID}")
#                 return True, data.get('patients', [])[0]
#         logger.warning(f"Patient not found or unexpected response for UUID: {patientUUID}")
#         return False, []
#     except Exception as e:
#         logger.error(f"Elastic search_patient error: {e}")
#         return False, []


def update_status_es(patientUUID, **fields):
    """
    Update an existing status record in Elasticsearch by patientUUID.
    Only provided fields will be updated. patientUUID will not be changed.
    Returns (success: bool, message: str)
    """
    es = es_client
    if not patientUUID:
        return False, "patientUUID is required."
    update_doc = {k: v for k, v in fields.items() if v is not None}
    if not update_doc:
        return False, "No fields to update."
    update_doc['updatedAt'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        es.update(index=STATUS_INDEX, id=patientUUID, body={"doc": update_doc}, refresh='wait_for')
        logger.info('Status updated', module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status', 'fields_count': len(update_doc)})
        return True, "Status updated successfully."
    except NotFoundError as nf:
        logger.warning('Status not found for update', module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status'})
        return False, "Status not found."
    except Exception as e:
        logger.error(f"Failed to update status: {e}", module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status'})
        return False, str(e)


def status_update(patientUUID, status=None, statusCode=None, splittedCategories=None, startedAt=None, completedAt=None, error_message=None):
    """
    Implements the /updateStatus API logic as a function, not an API endpoint.
    Updates status in Elasticsearch for the given patientUUID.
    Returns True if update is successful, else False.
    """
    logger.info(f"Updating status for patientUUID: {patientUUID}, status: {status}, statusCode: {statusCode}")
    update_fields = {
        "status": status,
        "statusCode": statusCode,
        "splittedCategories": splittedCategories,
        "startedAt": startedAt,
        "completedAt": completedAt,
        "error_message": error_message
    }
    # Remove patientUUID from update_fields if present
    update_fields = {k: v for k, v in update_fields.items() if k != 'patientUUID'}
    # If statusCode is provided, map to status string
    if update_fields.get('statusCode', None) is not None and STATUS_CODE_MAPPING:
        update_fields["status"] = STATUS_CODE_MAPPING.get(update_fields['statusCode'])
    success, message = update_status_es(patientUUID, **update_fields)

    if success:
        # print(success, message)
        logger.info(f"Status updated for patientUUID: {patientUUID}")
        return True
    else:
        logger.error(f"Failed to update status for patientUUID: {patientUUID}: {message}")
        return False


# Files index name
FILES_INDEX = Config.get('FILEDATA_INDEX', 'pdf_files_data')

# Add a new patient file record to Elasticsearch
def add_file_es(patientUUID, name, surName, folderPath, parentFile, splittedCategories=None, splittedFiles=None, **extra_fields):
    es = es_client
    doc = {
        'patientUUID': patientUUID,
        'name': name,
        'surName': surName,
        'folderPath': folderPath,
        'parentFile': parentFile,
        'splittedCategories': splittedCategories,
        'splittedFiles': splittedFiles or [],
    }
    doc.update(extra_fields)
    try:
        es.index(index=FILES_INDEX, id=patientUUID, body=doc, refresh='wait_for')
        logger.info('File data added', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'add_file'})
        return True, "File data added successfully."
    except Exception as e:
        logger.error(f"Failed to add file data: {e}", module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'add_file'})
        return False, str(e)

# Update an existing patient file record in Elasticsearch
def update_file_es(patientUUID, **fields):
    es = es_client
    if not patientUUID:
        return False, "patientUUID is required."
    update_doc = {k: v for k, v in fields.items() if v is not None}
    if not update_doc:
        return False, "No fields to update."
    
    try:
        es.update(index=FILES_INDEX, id=patientUUID, body={"doc": update_doc}, refresh='wait_for')
        logger.info('File data updated', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file', 'fields_count': len(update_doc)})
        return True, "File data updated successfully."
    except NotFoundError:
        logger.warning('File data not found for update', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file'})
        return False, "File data not found."
    except Exception as e:
        logger.error(f"Failed to update file data: {e}", module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file'})
        return False, str(e)

# Add filesdata function (replaces API call)
def add_filesdata(patientUUID, name, surName, folderPath, parentFile, splittedCategories=None, splittedFiles=None, **extra_fields):
    required = [patientUUID, name, surName, folderPath, parentFile]
    success, message = add_file_es(
        patientUUID=patientUUID,
        name=name,
        surName=surName,
        folderPath=folderPath,
        parentFile=parentFile,
        splittedCategories=splittedCategories,
        splittedFiles=splittedFiles,
        **extra_fields
    )
    if success:
        logger.info('Add filesdata function success', module='elasticLayer', extra={'function': 'add_filesdata'})
        return True
    else:
        logger.error('Add filesdata function failed', module='elasticLayer', extra={'function': 'add_filesdata', 'reason': message})
        return False

# Update filesdata function (replaces API call)
def update_filesdata(patientUUID, name=None, surName=None, folderPath=None, parentFile=None, splittedCategories=None, splittedFiles=None, **extra_fields):
    logger.info(f"Updating filesdata for patientUUID: {patientUUID}")
    update_fields = {}
    if name is not None:
        update_fields["name"] = name
    if surName is not None:
        update_fields["surName"] = surName
    if folderPath is not None:
        update_fields["folderPath"] = folderPath
    if parentFile is not None:
        update_fields["parentFile"] = parentFile
    if splittedCategories is not None:
        update_fields["splittedCategories"] = splittedCategories
    if splittedFiles is not None:
        update_fields["splittedFiles"] = splittedFiles
    update_fields.update(extra_fields)
    success, message = update_file_es(patientUUID, **update_fields)
    if success:
        logger.info('Update filesdata function success', module='elasticLayer', extra={'function': 'update_filesdata'})
        return True
    else:
        logger.error('Update filesdata function failed', module='elasticLayer', extra={'function': 'update_filesdata', 'reason': message})
        return False

