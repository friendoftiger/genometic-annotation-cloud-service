import os
# Get util configuration
from configparser import ConfigParser
config = ConfigParser(os.environ)
config.read(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'ann_config.ini'))

queue_url = config['ann']['AWS_SQS_JOB_REQUEST_TOPIC']

print(queue_url)