import os

basedir = os.path.abspath(os.path.dirname(__file__))
project_root = os.path.abspath(os.path.join(basedir, os.pardir))


def env(name, default=None):
  return os.environ[name] if name in os.environ else default


local_data_dir = env('DATA_DIR', os.path.join(project_root, 'data'))

class Config(object):
  GAS_LOG_LEVEL = env('GAS_LOG_LEVEL', 'INFO')
  GAS_LOG_FILE_PATH = env('GAS_LOG_FILE_PATH', os.path.join(project_root, 'log'))
  GAS_LOG_FILE_NAME = env('GAS_LOG_FILE_NAME', 'gas.log')

  WSGI_SERVER = 'werkzeug'
  CSRF_ENABLED = True

  GAS_HOST_IP = env('GAS_HOST_IP', '127.0.0.1')
  GAS_HOST_PORT = int(env('GAS_HOST_PORT', 5000))
  GAS_APP_HOST = env('GAS_APP_HOST', '127.0.0.1')
  GAS_SERVER_NAME = f"{GAS_HOST_IP}:{GAS_HOST_PORT}"

  SECRET_KEY = env('SECRET_KEY', 'local-dev-secret-change-me')
  AUTH_BACKEND = env('AUTH_BACKEND', 'dev')
  STORAGE_BACKEND = env('STORAGE_BACKEND', 'local')
  QUEUE_BACKEND = env('QUEUE_BACKEND', 'local')
  DATA_DIR = local_data_dir

  SQLALCHEMY_DATABASE_URI = env(
    'SQLALCHEMY_DATABASE_URI',
    'sqlite:///' + os.path.join(local_data_dir, 'gas-local.db'))
  SQLALCHEMY_TRACK_MODIFICATIONS = False

  GAS_CLIENT_ID = env('GAS_CLIENT_ID', 'local-dev-client')
  GAS_CLIENT_SECRET = env('GAS_CLIENT_SECRET', 'local-dev-secret')
  GLOBUS_AUTH_LOGOUT_URI = "https://auth.globus.org/v2/web/logout"

  # Set validity of pre-signed POST requests (in seconds)
  AWS_SIGNED_REQUEST_EXPIRATION = 60

  AWS_PROFILE_NAME = env('AWS_PROFILE_NAME')
  AWS_REGION_NAME = env('AWS_REGION_NAME', 'us-east-1')
  AWS_S3_INPUTS_BUCKET = env('AWS_S3_INPUTS_BUCKET', 'your-inputs-bucket')
  AWS_S3_RESULTS_BUCKET = env('AWS_S3_RESULTS_BUCKET', 'your-results-bucket')
  AWS_S3_KEY_PREFIX = env('AWS_S3_KEY_PREFIX', 'your-prefix/')
  AWS_S3_ACL = "private"
  AWS_S3_ENCRYPTION = "AES256"

  AWS_GLACIER_VAULT = env('AWS_GLACIER_VAULT', 'your-glacier-vault')

  AWS_SNS_JOB_REQUEST_TOPIC = env('AWS_SNS_JOB_REQUEST_TOPIC', 'arn:aws:sns:REGION:ACCOUNT:job_requests')
  AWS_SNS_JOB_COMPLETE_TOPIC = env('AWS_SNS_JOB_COMPLETE_TOPIC', 'arn:aws:sns:REGION:ACCOUNT:job_results')
  AWS_SNS_JOB_RESTORE_TOPIC = env('AWS_SNS_JOB_RESTORE_TOPIC', 'arn:aws:sns:REGION:ACCOUNT:glacier_restore')
  AWS_SNS_JOB_THAW_TOPIC = env('AWS_SNS_JOB_THAW_TOPIC', 'arn:aws:sns:REGION:ACCOUNT:glacier_thaw')
  AWS_DYNAMODB_ANNOTATIONS_TABLE = env('AWS_DYNAMODB_ANNOTATIONS_TABLE', 'your_annotations_table')

  MAIL_DEFAULT_SENDER = env('MAIL_DEFAULT_SENDER', 'noreply@example.com')

  # Time before free user results are archived (in seconds)
  FREE_USER_DATA_RETENTION = int(env('FREE_USER_DATA_RETENTION', 300))

  # AWS timezone
  AWS_SERVER_TIMEZONE = env('AWS_SERVER_TIMEZONE', 'America/Chicago')

  AWS_SQS_RESTORE_QUEUE_URL = env('AWS_SQS_RESTORE_QUEUE_URL', '')

class DevelopmentConfig(Config):
  DEBUG = True
  GAS_LOG_LEVEL = 'DEBUG'

class ProductionConfig(Config):
  DEBUG = False
  GAS_LOG_LEVEL = 'INFO'
  WSGI_SERVER = 'gunicorn.error'

class StagingConfig(Config):
  STAGING = True

class TestingConfig(Config):
  TESTING = True

### EOF
