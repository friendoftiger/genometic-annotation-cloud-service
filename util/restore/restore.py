import os
import sys
import boto3
import ast
import json
from botocore import exceptions
from boto3.dynamodb.conditions import Key

# Import utility helpers
sys.path.insert(1, os.path.realpath(os.path.pardir))
import helpers

# Get configuration
from configparser import ConfigParser
config = ConfigParser(os.environ)
config.read('restore_config.ini')

# Add utility code here
s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb', region_name=config['aws']["AwsRegionName"])
table = dynamodb.Table(config['aws']['AWS_DYNAMODB_ANNOTATIONS_TABLE'])
sqs = boto3.client('sqs')
sqsRestoreUrl = config['aws']['SQSRestoreUrl']
glacier = boto3.client('glacier')

# Function to get archive id list
def get_archive_id_list(user_id):
    try:
        response = table.query(
            IndexName = 'user_id_index',
            KeyConditionExpression=Key('user_id').eq(user_id),
            FilterExpression='attribute_exists(results_file_archive_id) and attribute_not_exists(s3_key_result_file)'
        )
        print("Succesfully got archive id list")
        return response['Items']
    except:
        print("Fail to get archive id list")
        return []

def restore(archive_id, job_id, tier='Expedited'):
    # Initiate to retrieve result file from archive in glacier
    try:
        # Reference: https://docs.aws.amazon.com/cli/latest/reference/glacier/initiate-job.html
        response = glacier.initiate_job(
            vaultName=config['aws']['AWS_S3_GLACIER_BUCKET'],
            jobParameters={
                'Type': 'archive-retrieval',
                'ArchiveId': archive_id,
                'SNSTopic': config['aws']['AWS_SNS_JOB_THAW_TOPIC'],
                'Description': job_id,
                'Tier': tier
            }
        )
        print(f"Initiate {tier} job {response['jobId']}")
    except glacier.exceptions.InsufficientCapacityException:
        print("Fail to find a fast way, try to find a standard way")
        restore(archive_id, tier='Standard')

while True:
    # Receive message from restore sqs
    response = sqs.receive_message(
        QueueUrl=sqsRestoreUrl,
        MaxNumberOfMessages=1,
        WaitTimeSeconds=10
    )
    try:  # Receive message
        message = response['Messages'][0]
        print("Get a message")
        message_body = json.loads(message['Body'])
        message_message = json.loads(message_body['Message'])  
        user_id = message_message['user_id']
        # Check user's role
        profile = helpers.get_user_profile(id=user_id)
        role = profile[4]

        # Get archive list
        if role == 'premium_user':
            archive_id_list = get_archive_id_list(user_id)
            for item in archive_id_list:
                archive_id = item['results_file_archive_id']
                job_id = item['job_id']
                print(f"Archive id: {archive_id}")
                print(f"Job id: {job_id}")
                restore(archive_id, job_id)

        # Delete message from SQS queue
        try:
            response = sqs.delete_message(
                QueueUrl=sqsRestoreUrl,
                ReceiptHandle=message['ReceiptHandle']
            )
            print("Successfully delete message from SQS") 
        except exceptions.ClientError as e:
            print(f"Error:{e}\nFail to delete message from SQS")
            continue
    except KeyError:
        print("No message in queue")
        continue

### EOF