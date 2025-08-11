from ESConnetion import es_client
from es_logging import logger
from datetime import datetime
from elasticsearch.exceptions import NotFoundError
from config import Config
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


files_index = Config.get('FILEDATA_INDEX', 'pdf_files_data')

def get_es_client():
    """
    Returns the singleton Elasticsearch client from ESConnetion.py
    """
    return es_client

def add_file_es(patientUUID, name, surName, folderPath, parentFile, splittedCategories=None, splittedFiles=None, **extra_fields):
    """
    Add a new patient file record to Elasticsearch.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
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
        es.index(index=files_index, id=patientUUID, body=doc, refresh='wait_for')
        logger.info('File data added', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'add_file'})
        return True, "File data added successfully."
    except Exception as e:
        logger.error(f"Failed to add file data: {e}", module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'add_file'})
        return False, str(e)

def update_file_es(patientUUID, **fields):
    """
    Update an existing patient file record in Elasticsearch by patientUUID.
    Only provided fields will be updated. patientUUID will not be changed.
    Returns (success: bool, message: str)
    """
    es = get_es_client()
    if not patientUUID:
        return False, "patientUUID is required."
    update_doc = {k: v for k, v in fields.items() if v is not None}
    if not update_doc:
        return False, "No fields to update."
    try:
        es.update(index=files_index, id=patientUUID, body={"doc": update_doc}, refresh='wait_for')
        # Only log keys, not values (avoid lists/large data)
        logger.info('File data updated', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file', 'fields_count': len(update_doc)})
        return True, "File data updated successfully."
    except NotFoundError:
        logger.warning('File data not found for update', module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file'})
        return False, "File data not found."
    except Exception as e:
        logger.error(f"Failed to update file data: {e}", module='filesDataESLayer', extra={'patientUUID': patientUUID, 'action': 'update_file'})
        return False, str(e)

def search_files_es(patientUUID=None, name=None, surName=None, folderPath=None, parentFile=None, from_=0, size=20, sort_by_name=False):
    """
    Search patient file records in Elasticsearch index using dynamic filters.
    Only non-empty parameters are included in the search.
    """
    es = get_es_client()
    must_clauses = []
    if patientUUID:
        must_clauses.append({"term": {"patientUUID": patientUUID}})
    if name:
        must_clauses.append({"query_string": {"default_field": "name", "query": f"*{name}*"}})
    if surName:
        must_clauses.append({"query_string": {"default_field": "surName", "query": f"*{surName}*"}})
    if folderPath:
        must_clauses.append({"term": {"folderPath": folderPath}})
    if parentFile:
        must_clauses.append({"term": {"parentFile": parentFile}})
    query = {
        "query": {
            "bool": {
                "must": must_clauses
            }
        }
    }
    if sort_by_name:
        query['sort'] = [{"name.keyword_ci": {"order": "asc"}}]
    if from_ is not None and size is not None:
        query['from'] = from_
        query['size'] = size
    try:
        result = es.search(index=files_index, body=query)
        # Only log which filters were used, not their values
        used_filters = [k for k, v in {'patientUUID': patientUUID, 'name': name, 'surName': surName, 'folderPath': folderPath, 'parentFile': parentFile}.items() if v]
        logger.debug('File data search', module='filesDataESLayer', extra={'filters_used': used_filters})
        return result['hits']['hits']
    except Exception as e:
        logger.error(f"Elasticsearch search error: {e}", module='filesDataESLayer', extra={'filters': {'patientUUID': patientUUID, 'name': name, 'surName': surName}})
        return []
