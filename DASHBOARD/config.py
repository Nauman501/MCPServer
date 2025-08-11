import os
from dotenv import load_dotenv

# Determine environment
ENV = os.environ.get('APP_ENV', 'local').lower()  # default to 'local'

# Map env to file
ENV_FILES = {
    'local': '.env.local',
    'uat': '.env.uat',
    'prod': '.env.prod',
}

# Load the correct .env file
env_file = ENV_FILES.get(ENV, '.env.local')
load_dotenv(env_file)
print(env_file)
# Helper to get config variables
class Config:
    @staticmethod
    def get(key, default=None):
        return os.environ.get(key, default)

# Example usage:
# from config import Config
# db_url = Config.get('DATABASE_URL')
# secret = Config.get('SECRET_KEY')

# You can use Config.get('VAR_NAME') anywhere in your app
