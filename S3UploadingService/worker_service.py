import os
import json
import time
import shutil
import requests
from config import Config
from file_upload import get_upload_url, upload_file, logger
from elastic_connection import es_client

# Load config from config.json if available, else create default
CONFIG_PATH = 'config.json'
if not os.path.exists(CONFIG_PATH):
    default_config = {
        "storage_path": "../storage",
        "retry_seconds": 10,
        "uploading_gap":3
    }
    with open(CONFIG_PATH, 'w') as f:
        json.dump(default_config, f, indent=2)

with open(CONFIG_PATH) as f:
    config_json = json.load(f)

storage_path = config_json["storage_path"]
retry_seconds = config_json["retry_seconds"]
uploading_gap = config_json["uploading_gap"]
index_name = Config.get("ELASTICSEARCH_INDEX", "pdf_status")
document_category = config_json.get("DocumentCategory", "ChiroPDF")

def search_approved_docs():
    query = {
        "query": {
            "bool": {
                "must": [
                    {"match":{"isDeleted": False}},
                    {"match": {"statusCode":70}}
                ]
            }
        }
    }
    res = es_client.search(index=index_name, body=query)

    return res['hits']['hits']

def update_doc_status(doc_id):
    es_client.update(index=index_name, id=doc_id, body={
        "doc": {
            "status": "completed",
            "statusCode": 80
        }
    })

def update_files_status(doc_id):
    index_name = "pdf_files_Data"
    es_client.update(index=index_name, id=doc_id, body={
        "doc": {
            "splittedFiles": [],
        }
    })

def process_patient_docs():
    logger.info("Starting document processing", module="worker_service")
    docs = search_approved_docs()
    logger.debug(f"Fetched docs: {docs}", module="worker_service")
    time.sleep(2)
    for doc in docs:
        source = doc['_source']
        doc_id = doc['_id']
        patient_uuid = source['patientUUID']

        # Upload the only PDF file in storage_path/patient_uuid/ as parent PDF
        patient_folder = os.path.join(storage_path, patient_uuid)
        if os.path.exists(patient_folder):
            pdf_files = [f for f in os.listdir(patient_folder)
                         if f.lower().endswith('.pdf') and os.path.isfile(os.path.join(patient_folder, f))]
            if len(pdf_files) == 1:
                parent_pdf_name = pdf_files[0]
                parent_pdf_path = os.path.join(patient_folder, parent_pdf_name)
                additional_data = json.dumps({
                    "patientUUID": patient_uuid,
                    "dateOfBirth": source.get("dateOfBirth", ""),
                    "name": source.get("name", ""),
                    "surName": source.get("surName", ""),
                    "parentFile": True
                })
                doc_metadata = {
                    "Name": parent_pdf_name,
                    "DocumentCategory": document_category,
                    "FolderAlias": f"PatientData/{patient_uuid}/parentFile",
                    "FileName": parent_pdf_name,
                    "ContentType": "application/pdf",
                    "OverWriteFile": False,
                    "FilePath": parent_pdf_path,
                    "AdditionalData": additional_data,
                    "DOB": source.get("DOB", "")
                }
                while True:
                    file_upload_response = get_upload_url(doc_metadata)
                    if file_upload_response:
                        success = upload_file(file_upload_response)
                        if success:
                            logger.info(f"Uploaded parent PDF {parent_pdf_name} for patient {patient_uuid}", module="worker_service", extra={"patientUUID": patient_uuid, "file": parent_pdf_name})
                            break
                        else:
                            logger.error(f"Upload failed for parent PDF {parent_pdf_name}, retrying in {retry_seconds} seconds...", module="worker_service", extra={"patientUUID": patient_uuid, "file": parent_pdf_name})
                    else:
                        logger.error(f"Failed to get upload URL for parent PDF {parent_pdf_name}, retrying in {retry_seconds} seconds...", module="worker_service", extra={"patientUUID": patient_uuid, "file": parent_pdf_name})
                    time.sleep(retry_seconds)
                time.sleep(uploading_gap)
            elif len(pdf_files) == 0:
                logger.warning(f"No parent PDF file found in {patient_folder} for patient {patient_uuid}", module="worker_service", extra={"patientUUID": patient_uuid})
            else:
                logger.warning(f"Multiple PDF files found in {patient_folder} for patient {patient_uuid}, skipping parent PDF upload.", module="worker_service", extra={"patientUUID": patient_uuid})

        # Only one folder named 'categories' per patient
        categories_path = os.path.join(storage_path, patient_uuid, 'categories')
        if not os.path.exists(categories_path):
            continue
        for file_name in os.listdir(categories_path):
            if not file_name.lower().endswith('.pdf'):
                continue
            file_path = os.path.join(categories_path, file_name)
            additional_data = json.dumps({
                "patientUUID": patient_uuid,
                "dateOfBirth": source.get("dateOfBirth", ""),
                "name": source.get("name", ""),
                "surName": source.get("surName", "")
            })
            doc_metadata = {
                "Name": file_name,
                "DocumentCategory": document_category,
                "FolderAlias": f"PatientData/{patient_uuid}",
                "FileName": file_name,
                "ContentType": "application/pdf",
                "OverWriteFile": False,
                "FilePath": file_path,
                "AdditionalData": additional_data,
                "DOB": source.get("DOB", "")
            }
            while True:
                file_upload_response = get_upload_url(doc_metadata)
                if file_upload_response:
                    success = upload_file(file_upload_response)
                    if success:
                        logger.info(f"Uploaded and updated status for {file_name} of patient {patient_uuid}", module="worker_service", extra={"patientUUID": patient_uuid, "file": file_name})
                        break
                    else:
                        logger.error(f"Upload failed for {file_name}, retrying in {retry_seconds} seconds...", module="worker_service", extra={"patientUUID": patient_uuid, "file": file_name})
                else:
                    logger.error(f"Failed to get upload URL for {file_name}, retrying in {retry_seconds} seconds...", module="worker_service", extra={"patientUUID": patient_uuid, "file": file_name})
                time.sleep(retry_seconds)
            time.sleep(uploading_gap)

        # After all files, delete patient folder
        patient_folder = os.path.join(storage_path, patient_uuid)
        if os.path.exists(patient_folder):
            shutil.rmtree(patient_folder)
            logger.info(f"Deleted folder {patient_folder}", module="worker_service", extra={"patientUUID": patient_uuid})
            update_doc_status(doc_id)
            update_files_status(doc_id)
            logger.info(f"Updated document status for {doc_id}", module="worker_service", extra={"doc_id": doc_id})

if __name__ == "__main__":
    logger.info("Starting worker service for patient document processing...", module="worker_service")
    while True:
        try:
            process_patient_docs()
        except Exception as e:
            logger.error(f"Worker service encountered an error: {e}", module="worker_service", extra={"error": str(e)})
        logger.info(f"waiting for {retry_seconds}", module="worker_service")
        time.sleep(retry_seconds)