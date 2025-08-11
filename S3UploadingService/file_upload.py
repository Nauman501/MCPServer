import os
import json
import requests
import time
import hmac
import hashlib
import base64
import uuid
import urllib.parse
import jwt

from logger import logger
from config import Config  # This must be a dict, like: Config = json.load(open("config.json"))

MIMETYPE = {
    'pdf': 'application/pdf',
    'txt': 'text/plain',
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'png': 'image/png',
    # Add more as needed
}


def generate_jwt_token(claims, secret):
    return jwt.encode(claims, secret, algorithm='HS256')


def compute_md5_base64(data_bytes):
    md5_hash = hashlib.md5(data_bytes).digest()
    return base64.b64encode(md5_hash).decode()


def generate_hmac_signature(public_key, private_key, method, uri, timestamp, nonce, body_bytes):
    encoded_uri = urllib.parse.quote(uri.lower(), safe='').lower()
    request_content_base64 = compute_md5_base64(body_bytes)
    data = f"{public_key}{method}{encoded_uri}{timestamp}{nonce}{request_content_base64}"
    secret_bytes = base64.b64decode(private_key)
    signature = hmac.new(secret_bytes, data.encode('utf-8'), hashlib.sha256).digest()
    return base64.b64encode(signature).decode(), request_content_base64


def get_upload_url(doc_metadata):
    try:
        dms_api_url = Config.get('DMS_API_URL')
        jwt_token_key = Config.get('JWT_TOKEN_KEY')
        hmac_public_key = Config.get('HMAC_PUBLIC_KEY')
        hmac_private_key = Config.get('HMAC_PRIVATE_KEY')

        if not all([dms_api_url, jwt_token_key, hmac_public_key, hmac_private_key]):
            raise ValueError("One or more required config keys are missing.")

        url = f"{dms_api_url}/api/AWS/UploadFile"
        claims = {"DocMetaData": json.dumps(doc_metadata)}
        token = generate_jwt_token(claims, jwt_token_key)
        payload = {"Token": token}
        nonce = str(uuid.uuid4())
        timestamp = str(int(time.time()) - 50)
        body = json.dumps(payload)
        method = "POST"

        signature, request_content_base64 = generate_hmac_signature(
            hmac_public_key,
            hmac_private_key,
            method,
            url,
            timestamp,
            nonce,
            body.encode()
        )

        headers = {
            "Authorization": f"amx {hmac_public_key}:{signature}:{nonce}:{timestamp}"
        }

        logger.debug(f"Requesting upload URL for file: {doc_metadata['FileName']}", module="file_upload", extra={"file": doc_metadata['FileName']})
        response = requests.post(url, json=payload, headers=headers)
        logger.info(f"response from upload url : {response}", module="file_upload", extra={"file": doc_metadata['FileName'], "status_code": response.status_code})
        if response.status_code == 200:
            response_string = response.text
            if response_string:
                file_upload_response = response.json()
                file_upload_response['FilePath'] = doc_metadata['FilePath']
                return file_upload_response
            else:
                logger.error(f"Empty response string for file upload URL. FileName: {doc_metadata['FileName']}", module="file_upload", extra={"file": doc_metadata['FileName']})
                return None
        else:
            logger.error(f"Error getting upload URL. FileName: {doc_metadata['FileName']}, HTTP Status: {response.status_code}, Reason: {response.text}", module="file_upload", extra={"file": doc_metadata['FileName'], "status_code": response.status_code, "reason": response.text})
            return None

    except Exception as e:
        logger.error(f"Error getting upload URL: {e}", module="file_upload", extra={"error": str(e)})
        return None


def upload_file(file_upload_response):
    try:
        file_path = file_upload_response['FilePath']
        url = file_upload_response['URL']
        ext = os.path.splitext(file_path)[1][1:].lower()
        content_type = MIMETYPE.get(ext, 'application/octet-stream')

        with open(file_path, 'rb') as f:
            logger.debug(f"Uploading file: {file_path}", module="file_upload", extra={"file": file_upload_response.get('FileName', file_path)})
            response = requests.put(url, data=f, headers={'Content-Type': content_type})
            if response.status_code == 200:
                logger.info(f"File uploaded successfully. FileName: {file_upload_response['FileName']}, Status: {response.status_code}", module="file_upload", extra={"file": file_upload_response['FileName'], "status_code": response.status_code})
                return True
            else:
                logger.error(f"Failed to upload file. FileName: {file_upload_response['FileName']}, Status: {response.status_code}, Reason: {response.reason}", module="file_upload", extra={"file": file_upload_response['FileName'], "status_code": response.status_code, "reason": response.reason})
                return False

    except Exception as e:
        logger.error(f"Exception occurred while uploading file. FileName: {file_upload_response.get('FileName', 'Unknown')}: {e}", module="file_upload", extra={"file": file_upload_response.get('FileName', 'Unknown'), "error": str(e)})
        return False
