from datetime import datetime
from ESConnection import es_client
from config import Config

LOG_INDEX = Config.get('LOG_INDEX', 'pdf_splitter_log')

class ESLogger:
    def __init__(self, index=LOG_INDEX):
        self.es = es_client
        self.index = index


    def log(self, level, message, module=None, extra=None, error=False):
        doc = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'level': level.upper(),
            'message': message,
            'module': module or '',
            'extraData': extra if isinstance(extra, dict) else {},
            'error': error
        }
        try:
            self.es.index(index=self.index, body=doc)
        except Exception as e:
            # Fallback: print to console if ES fails
            print(f"[LOGGING ERROR] Could not log to ES: {e}\nOriginal log: {doc}")


    def info(self, message, module=None, extra=None, error=False):
        self.log('INFO', message, module, extra, error)

    def warning(self, message, module=None, extra=None, error=False):
        self.log('WARNING', message, module, extra, error)

    def error(self, message, module=None, extra=None, error=True):
        self.log('ERROR', message, module, extra, error)

    def debug(self, message, module=None, extra=None, error=False):
        self.log('DEBUG', message, module, extra, error)

logger = ESLogger()
