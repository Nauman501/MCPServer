from ESConnetion import es_client
from es_logging import logger
from datetime import datetime
from elasticsearch.exceptions import NotFoundError
from config import Config

status_index = Config.get('STATUS_INDEX', 'pdf_status')
# Elasticsearch index Name

def get_es_client():
    """
    Returns the singleton Elasticsearch client from ESConnetion.py
    """
    return es_client

def add_status_es(patientUUID, name, surName, dateOfBirth, genderCode, genderName, status, statusCode=None, actualCategories=None, splittedCategories=None, startedAt=None, completedAt=None, error_message=None, **extra_fields):
    """
    Add a new status record to Elasticsearch.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    doc = {
        'patientUUID': patientUUID,
        'name': name,
        'surName': surName,
        'dateOfBirth': dateOfBirth,
        'genderCode': genderCode,
        'genderName': genderName,
        'status': status,
        'statusCode': statusCode,
        'isActive': True,
        'isDeleted': False,
        'createdAt': now_str,
        'updatedAt': now_str,
        'actualCategories': actualCategories,
        'splittedCategories': splittedCategories,
        'startedAt': startedAt,
        'completedAt': completedAt,
        'error_message': error_message
    }
    doc.update(extra_fields)
    try:
        es.update(index=status_index, id=patientUUID, body={"doc": doc, "doc_as_upsert": True}, refresh='wait_for')
        logger.info('Status added/updated', module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'add_status', 'status': status})
        return True, "Status added successfully."
    except Exception as e:
        logger.error(f"Failed to add/update status: {e}", module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'add_status'})
        return False, str(e)

def update_status_es(patientUUID, **fields):
    """
    Update an existing status record in Elasticsearch by patientUUID.
    Only provided fields will be updated. patientUUID will not be changed.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
    if not patientUUID:
        return False, "patientUUID is required."
    update_doc = {k: v for k, v in fields.items() if v is not None}
    if not update_doc:
        return False, "No fields to update."
    update_doc['updatedAt'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        es.update(index=status_index, id=patientUUID, body={"doc": update_doc}, refresh='wait_for')
        logger.info('Status updated', module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status', 'fields_count': len(update_doc)})
        return True, "Status updated successfully."
    except NotFoundError as nf:
        logger.warning('Status not found for update', module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status'})
        return False, "Status not found."
    except Exception as e:
        logger.error(f"Failed to update status: {e}", module='statusESlayer', extra={'patientUUID': patientUUID, 'action': 'update_status'})
        return False, str(e)

def search_status_es(patientUUID=None, name=None, surName=None, dateOfBirth=None, genderName=None, statusCode=None, status=None, from_=0, size=20, sort_by_updated_time=True, sort_by_name=False):
    """
    Search status records in Elasticsearch index using specific filters.
    Only non-empty parameters are included in the search.
    If no filters are provided, return documents paginated and sorted by updatedAt descending.
    """
    es = get_es_client()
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
        
    if statusCode is not None:  # Allow 0 as valid
        must_clauses.append({"term": {"statusCode": statusCode}})

        
    query = {
        "query": {
            "bool": {
                "must": must_clauses
            }
        }
    }

    from_ = max(from_ - 1, 0) * size

    # If no filters provided, always sort by updatedAt desc
    if sort_by_updated_time:
        query['sort'] = [{"updatedAt": {"order": "desc"}}]
    if sort_by_name:
        query['sort'] = [{"name.keyword_ci": {"order": "asc"}}]
    if from_ is not None and size is not None:
        query['from'] = from_
        query['size'] = size
    try:
        result = es.search(index=status_index, body=query)
        used_filters = [k for k, v in {'patientUUID': patientUUID, 'name': name, 'surName': surName, 'dateOfBirth': dateOfBirth, 'genderName': genderName, 'statusCode': statusCode, 'status': status}.items() if v]
        logger.debug('Status search', module='statusESlayer', extra={'filters_used': used_filters})
        return result['hits']['hits'], "success"
    except Exception as e:
        logger.error(f"Elasticsearch search error: {e}", module='statusESlayer', extra={'filters': {'patientUUID': patientUUID, 'name': name, 'surName': surName}})
        return [], str(e)
