import os
import logging
from datetime import datetime
import shutil
from logging.handlers import RotatingFileHandler

LOG_FILE = 'app.log'
LOG_FORMAT = '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
LOG_LEVEL = logging.INFO

# Elastic logging selection
def get_logger_backend():
    elastic_logging = os.environ.get('ELASTIC_LOGGING', 'False').lower() == 'true'
    if elastic_logging:
        try:
            from es_logging import logger as es_logger
            return es_logger
        except Exception as e:
            print(f"[LOGGER WARNING] Could not import ESLogger, falling back to file logger: {e}")
    # Fallback to file logger
    return LoggerSetup().setup_logger()

# Singleton logger setup

# Wrapper to unify logger interface for both ESLogger and standard logger
class LoggerWrapper:
    def __init__(self, backend_logger):
        self._backend = backend_logger

    def info(self, message, module=None, extra=None, error=False):
        if hasattr(self._backend, 'info'):
            try:
                self._backend.info(message, module=module, extra=extra, error=error)
            except TypeError:
                self._backend.info(message)

    def warning(self, message, module=None, extra=None, error=False):
        if hasattr(self._backend, 'warning'):
            try:
                self._backend.warning(message, module=module, extra=extra, error=error)
            except TypeError:
                self._backend.warning(message)

    def error(self, message, module=None, extra=None, error=True):
        if hasattr(self._backend, 'error'):
            try:
                self._backend.error(message, module=module, extra=extra, error=error)
            except TypeError:
                self._backend.error(message)

    def debug(self, message, module=None, extra=None, error=False):
        if hasattr(self._backend, 'debug'):
            try:
                self._backend.debug(message, module=module, extra=extra, error=error)
            except TypeError:
                self._backend.debug(message)

class LoggerSingleton:
    _logger = None

    @classmethod
    def get_logger(cls):
        if cls._logger is None:
            backend = get_logger_backend()
            cls._logger = LoggerWrapper(backend)
        return cls._logger

class LoggerSetup:
    def __init__(self, config=None):
        # Default log_dir is ./log relative to this file
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.config = config or {}
        self.log_dir = self.config.get("log_dir", os.path.join(base_dir, "log"))

    def setup_logger(self):
        now = datetime.now()
        year_str = now.strftime('%Y')
        month_str = now.strftime('%m')
        day_str = now.strftime('%d')
        day_month_year = now.strftime('%d%m%Y')
        # Log directory: .../log/YYYY/MM/DDMMYYYY
        log_dir = os.path.join(self.log_dir, year_str, month_str, day_month_year)
        os.makedirs(log_dir, exist_ok=True)

        logger = logging.getLogger("PDFSplitter")
        logger.setLevel(logging.DEBUG)

        if logger.hasHandlers():
            logger.handlers.clear()


        self._add_handler(logger, log_dir, 'info', logging.INFO, day_month_year)
        self._add_handler(logger, log_dir, 'debug', logging.DEBUG, day_month_year)
        self._add_handler(logger, log_dir, 'warning', logging.WARNING, day_month_year)
        self._add_handler(logger, log_dir, 'error', logging.ERROR, day_month_year)

        self._cleanup_old_logs(self.log_dir, days_to_keep=60)

        return logger

    def _add_handler(self, logger, log_dir, level_name, level, day_month_year):
        log_file = os.path.join(log_dir, f"{level_name}_({day_month_year}).log")

        handler = logging.FileHandler(log_file, encoding='utf-8')
        handler.setLevel(level)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        # Only log records of the exact level
        handler.addFilter(lambda record: record.levelno == level)
        logger.addHandler(handler)

    def _cleanup_old_logs(self, base_log_dir, days_to_keep=30):
        now = datetime.now()
        cutoff_time = now.timestamp() - (days_to_keep * 86400)

        for dirpath, dirnames, filenames in os.walk(base_log_dir):
            for filename in filenames:
                file_path = os.path.join(dirpath, filename)
                if os.path.isfile(file_path):
                    file_mtime = os.path.getmtime(file_path)
                    if file_mtime < cutoff_time:
                        os.remove(file_path)
                        logging.info(f"Removed old log file: {file_path}")
