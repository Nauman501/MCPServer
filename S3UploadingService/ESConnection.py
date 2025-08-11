from elasticsearch import Elasticsearch
from config import Config

class ESLayer:
    _instance = None
    _es_client = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ESLayer, cls).__new__(cls)
            cls._instance._init_connection()
        return cls._instance

    def _init_connection(self):
        if ESLayer._es_client is None:
            host = Config.get('ELASTICSEARCH_HOST', 'localhost')
            port = int(Config.get('ELASTICSEARCH_PORT', 9200))
            user = Config.get('ELASTICSEARCH_USERNAME', None)
            password = Config.get('ELASTICSEARCH_PASSWORD', None)
            scheme = Config.get('ES_SCHEME', 'http')
            es_kwargs = {
                'hosts': [{
                    'host': host,
                    'port': port,
                    'scheme': scheme
                }],
                'verify_certs': False,
                'request_timeout': 5
            }
            if user and password:
                es_kwargs['http_auth'] = (user, password)
            ESLayer._es_client = Elasticsearch(**es_kwargs)

    @property
    def client(self):
        return ESLayer._es_client

# Singleton instance and direct client access
es_layer = ESLayer()
es_client = es_layer.client