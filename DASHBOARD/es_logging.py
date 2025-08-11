from datetime import datetime
from ESConnection import es_client
from config import Config

LOG_INDEX = Config.get('LOG_INDEX', 'pdf_dashboard_log')

class ESLogger:
    def __init__(self, index=LOG_INDEX):
        self.es = es_client
        self.index = index

    def log(self, level, message, module=None, extra=None):
        doc = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'level': level.upper(),
            'message': message,
            'module': module or '',
            'extraData': extra if isinstance(extra, dict) else {}
        }
    
        try:
            self.es.index(index=self.index, body=doc)
        except Exception as e:
            # Fallback: print to console if ES fails
            print(f"[LOGGING ERROR] Could not log to ES: {e}\nOriginal log: {doc}")

    def info(self, message, module=None, extra=None):
        self.log('INFO', message, module, extra)

    def warning(self, message, module=None, extra=None):
        self.log('WARNING', message, module, extra)

    def error(self, message, module=None, extra=None):
        self.log('ERROR', message, module, extra)

    def debug(self, message, module=None, extra=None):
        self.log('DEBUG', message, module, extra)

# Usage example (import and use in other modules):
# from es_logging import ESLogger
# logger = ESLogger()
# logger.info('Patient added', module='patientESLayer', extra={'patientUUID': '...'} )

logger = ESLogger()
