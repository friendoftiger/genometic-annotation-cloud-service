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
config.read('thaw_config.ini')

s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb', region_name=config['aws']["AwsRegionName"])
table = dynamodb.Table(config['aws']['AWS_DYNAMODB_ANNOTATIONS_TABLE'])
sqs = boto3.client('sqs')
glacier = boto3.client('glacier')
sqsThawUrl = config['aws']['SQSThawUrl']
vault = config['aws']['AWS_S3_GLACIER_BUCKET']
# Add utility code here
while True:
    # Receive message from thaw sqs
    response = sqs.receive_message(
            QueueUrl=sqsThawUrl,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=10
        ) 
    try: 
        message = response['Messages'][0]
        receipt_handle = message['ReceiptHandle']
        message_body = json.loads(message['Body'])
        message_message = json.loads(message_body['Message'])
        print(f"Message Message{message_message}\n")
        glacier_job_id = message_message['JobId']   
        archive_id = str(message_message['ArchiveId'])
        job_id = message_message['JobDescription']
        print(f"Glacier job id: {glacier_job_id}")
        print(f"Archive id: {archive_id}")
        print(f"Job id: {job_id}")

        # Get thawed file
        try:
            # Reference: https://docs.aws.amazon.com/cli/latest/reference/glacier/get-job-output.html
            response = glacier.get_job_output(
                vaultName=vault,
                jobId=glacier_job_id
            )
            print("Successfully thawed the file")
        except:
            print("Faile to thaw the file")
            continue

        thawed = response['body'].read()

        
        # Get result file parameters
        try:
            response = table.get_item(Key = { 'job_id': job_id })
            print("Succesfully got item from dynamodb")
            item = response['Item']
            user_id = item['user_id']
            results_file_archive_id = item['results_file_archive_id']
            input_file_name = item['input_file_name']
            results_file_name = input_file_name.rstrip('.vcf') + '.annot.vcf'
            host = config['aws']['HOST']
            result_file_key = f"{host}/{user_id}/{job_id}/{results_file_name}"

            print(f"Job id: {job_id}")
            print(f"Result file key: {result_file_key}")
        except:
            print("Fail to get item from dynamodb")
            continue
        
        # Upload result file to S3
        try:
            response = s3.put_object(
                Body=thawed,
                Bucket=config['aws']['RESULT_BUCKET'],
                Key=result_file_key
            )
            print("Successfully uploaded result file to S3")
        except:
            print("Fail to upload result file to S3")
            continue

        # Update dynamodb
        try:
            response = table.update_item(
                Key={'job_id': job_id},
                UpdateExpression='SET s3_key_result_file = :key_result_file REMOVE results_file_archive_id',
                ExpressionAttributeValues={':key_result_file': result_file_key},
                ReturnValues="UPDATED_NEW"
            )
            print("Successfully updated dynamodb")
        except:
            print("Fail to update dynamodb")

        # Delete message from SQS queue
        try:
            response = sqs.delete_message(
                QueueUrl=sqsThawUrl,
                ReceiptHandle=message['ReceiptHandle']
            )
            print("Successfully delete message from SQS") 
        except exceptions.ClientError as e:
            print(f"Error:{e}\nFail to delete message from SQS")
            continue
    except:
        print("No message in queue")
        continue

### EOF
