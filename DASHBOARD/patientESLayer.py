from ESConnetion import es_client
from es_logging import logger
import uuid
from datetime import datetime
from config import Config
from elasticsearch.exceptions import NotFoundError


patient_index = Config.get('PATIENT_INDEX', 'pdf_patient')

def get_es_client():
    """
    Returns the singleton Elasticsearch client from ESConnetion.py
    """
    return es_client

def update_patient_es(patientUUID, name=None, surName=None, dateOfBirth=None, genderCode=None, genderName=None, isMigrated=None, actualCategories=None, **extra_fields):
    """
    Update an existing patient in Elasticsearch by patientUUID.
    Only provided fields will be updated. patientUUID will not be changed.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
    if not patientUUID:
        return False, "patientUUID is required."

    update_doc = {}
    if name not in [None, ""]:
        update_doc['name'] = name
    if surName not in [None, ""]:
        update_doc['surName'] = surName
    if dateOfBirth not in [None, ""]:
        update_doc['dateOfBirth'] = dateOfBirth
    if genderCode not in [None, ""]:
        update_doc['genderCode'] = genderCode
    if genderName not in [None, ""]:
        update_doc['genderName'] = genderName
    if isMigrated is not None:  # boolean, don't check for empty string
        update_doc['isMigrated'] = isMigrated
    if actualCategories not in [None, ""]:  # string or list
        update_doc['actualCategories'] = actualCategories
    # Only add extra fields that are not lists or dicts
    for k, v in extra_fields.items():
        if not isinstance(v, (list, dict)):
            update_doc[k] = v

    if not update_doc:
        return False, "No fields to update."

    try:
        update_doc['updatedAt'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')  # Update with current date and time
        es.update(index=patient_index, id=patientUUID, body={"doc": update_doc}, refresh='wait_for')
        logger.info('Patient updated', module='patientESLayer', extra={'patientUUID': patientUUID, 'action': 'update_patient', 'fields_count': len(update_doc)})
        return True, "Patient updated successfully."
    except NotFoundError:
        logger.warning('Patient not found for update', module='patientESLayer', extra={'patientUUID': patientUUID, 'action': 'update_patient'})
        return False, "Patient not found."
    except Exception as e:
        logger.error(f"Failed to update patient: {e}", module='patientESLayer', extra={'patientUUID': patientUUID, 'action': 'update_patient'})
        return False, str(e)




def search_patients_es(patientUUID=None, name=None, surName=None, dateOfBirth=None, genderName=None, page=1, per_page=20, sort_by_updated_time=True, sort_by_name=False):
    """
    Search patients in Elasticsearch index using dynamic filters.
    Returns paginated results and metadata for API responses.
    """
    print("Searching patients with filters:", name, surName, dateOfBirth, genderName, "page:", page, "per_page:", per_page)
    es = get_es_client()
    must_clauses = []

    # Always filter for active and not deleted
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

    # Sorting
    if sort_by_name:
        query['sort'] = [{"name.keyword_ci": {"order": "asc"}}]
    if sort_by_updated_time:
        query['sort'] = [{"updatedAt": {"order": "desc"}}]

    # Pagination
    from_ = max(page - 1,0) * per_page
    query['from'] = from_
    query['size'] = per_page

    try:
        result = es.search(index=patient_index, body=query)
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
        logger.error(f"Elasticsearch search error: {e}", module='patientESLayer', extra={'filters': {'patientUUID': patientUUID, 'name': name, 'surName': surName}})
        return {
            "patients": [],
            "total": 0,
            "page": page,
            "per_page": per_page,
            "total_pages": 0
        }

def add_patient_es(name, surName, dateOfBirth, genderCode, genderName, isMigrated=False, patientUUID=None, **extra_fields):
    """
    Add a new patient to Elasticsearch.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
    if not patientUUID:
        patientUUID = str(uuid.uuid4())
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    doc = {
        'patientUUID': patientUUID,
        'name': name,
        'surName': surName,
        'dateOfBirth': dateOfBirth,
        'genderCode': genderCode,
        'genderName': genderName,
        'isMigrated': isMigrated,
        'createAt': now_str,
        'updateAt': now_str,
        'isActive': True,
        'isDeleted': False,
    }
    try:
        # Check for existing patient with exact match and active/not deleted
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"name.keyword_ci": name}},
                        {"term": {"surName.keyword_ci": surName}},
                        {"term": {"dateOfBirth": dateOfBirth}},
                        {"term": {"genderCode": genderCode}},
                        {"term": {"isActive": True}},
                        {"term": {"isDeleted": False}}
                    ]
                }
            }
        }
        result = es.search(index=patient_index, body=query)
        if result['hits']['total']['value'] > 0:
            logger.warning('Patient already exists', module='patientESLayer', extra={'name': name, 'surName': surName, 'dateOfBirth': dateOfBirth, 'genderCode': genderCode})
            return False, "Patient already exists."
        es.index(index=patient_index, id=patientUUID, body=doc, refresh='wait_for')
        logger.info('Patient added', module='patientESLayer', extra={'patientUUID': patientUUID, 'action': 'add_patient'})
        return True, "Patient added successfully."
    except Exception as e:
        logger.error(f"Failed to add patient: {e}", module='patientESLayer', extra={'name': name, 'surName': surName, 'dateOfBirth': dateOfBirth, 'genderCode': genderCode})
        return False, str(e)



