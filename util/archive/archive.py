import os
import sys
import json
import boto3
import ast
from botocore.client import Config
from botocore import exceptions
# Import utility helpers
sys.path.insert(1, os.path.realpath(os.path.pardir))
import helpers

# Get configuration
from configparser import ConfigParser
config = ConfigParser(os.environ)
config.read('archive_config.ini')

# Add utility code here
# Connect to SQS and get the message queue
sqs = boto3.client('sqs')
queue_url = config['aws']['AWS_SQS_JOB_ARCHIVE_TOPIC']
s3 = boto3.client('s3')
result_bucket = config['aws']['AWS_S3_RESULTS_BUCKET']
dynamo = boto3.client('dynamodb')
table = config['aws']['AWS_DYNAMODB_ANNOTATIONS_TABLE']
glacier = boto3.client('glacier')
vault = config['aws']['AWS_S3_GLACIER_BUCKET']

# Poll the message queue in a loop
while True:
    # Attemp to read a message from the queue
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=1,  
        WaitTimeSeconds=10
    )
    try:  # Receive message
        message = response['Messages'][0]
        print("Get a message")
        print(f"Message: {message}")
        message_body = json.loads(message['Body'])
        print(f"Message Body: {message_body}")
        message_message = json.loads(message_body['Message'])
        print(f"Message Message: {message_message}")
        result_message = message_message['Attributes']
        print(f"Result Message: {result_message}")

        try: 
            s3_key_result_file = result_message['s3_key_result_file']
            parts = s3_key_result_file.split('/')
            user_id = parts[1]
            job_id = parts[2]
            print("*******************")
            print("Extracted parameter:")
            print(f"Job  ID: {job_id}")
            print(f"User ID: {user_id}")
            print(f"S3 Key of Result File: {s3_key_result_file}")
            print("*******************")
        except KeyError: 
            print("Can not retrieve parameters")
            continue
    except KeyError: # No messages in queue
        print("No message in queue")
        continue
    # Get result file from S3
    try:
        # Reference: https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html
        response1 = s3.get_object(
            Bucket=result_bucket,
            Key=s3_key_result_file
        )
        result_file = response1['Body'].read()
        print(f"Successfully get result file {s3_key_result_file} from S3")
    except exceptions.ClientError as e: 
        print(f"Error:{e}\nFail to get result file {s3_key_result_file}")
        continue

    # Upload result file to Glacier
    try:
        # Reference: https://docs.aws.amazon.com/cli/latest/reference/glacier/upload-archive.html
        response2 = glacier.upload_archive(
            vaultName=vault,
            body=result_file
        )
        archive_id = response2['archiveId']
        location = response2['location']
        print(f"Successfully upload result file {s3_key_result_file} to Glacier with archive id {archive_id}")
    except:
        print("Fail to upload result file to Glacier")
        continue

    # Add glacier archive id and remove result file to dynamedb
    try:
        dynamo.update_item(
            TableName=table,
            Key={'job_id': {'S': job_id}},
            UpdateExpression='SET results_file_archive_id = :id REMOVE s3_key_result_file',
            ExpressionAttributeValues={':id': {'S': archive_id}}
        )
        print(f"Successfully update result file {s3_key_result_file} with archive id {archive_id} to dynamodb")
    except exceptions.ClientError as e:
        print(f"Error:{e}\nFail to update job {job_id} to dynamoDB")
        continue

    # Remove result file from S3
    try:
        # Reference: https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteObject.html
        s3.delete_object(
            Bucket=result_bucket,
            Key=s3_key_result_file
        )
        print(f"Successfully remove result file {s3_key_result_file} from S3") 
    except exceptions.ClientError as e:
        print(f"Error:{e}\nFail to delete {s3_key_result_file} from result bucket")
        continue

### EOF