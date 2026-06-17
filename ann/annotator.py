import uuid
import subprocess
import os
import json
import shutil
import boto3
from botocore.client import Config

# Get util configuration
from configparser import ConfigParser
config = ConfigParser(os.environ)
config.read(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'ann_config.ini'))

# Connect to SQS and get the message queue
sqs = boto3.client('sqs')
queue_url = config['ann']['AWS_SQS_JOB_REQUEST_TOPIC']

# Poll the message queue in a loop
while True:
    # Attemp to read a message from the queue
    # Reference: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_ReceiveMessage.html
    messages = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=1,
        WaitTimeSeconds=10
    )

    # Use long polling
    # If message read, extract job parameters from the message body
    if 'Messages' in messages:
        message = messages['Messages'][0]
        
        # Extract and print each parameter
        outer_data = json.loads(message['Body'])
        inner_message = outer_data['Message']
        message_data = json.loads(inner_message)

        # Extract and print each parameter
        job_id = message_data['job_id']
        user_id = message_data['user_id']
        input_file_name = message_data['input_file_name']
        s3_inputs_bucket = message_data['s3_inputs_bucket']
        s3_key_input_file = message_data['s3_key_input_file']
        submit_time = message_data['submit_time']
        job_status = message_data['job_status']

        print("*******************")
        print("Extracted parameter:")
        print(f"Job  ID: {job_id}")
        print(f"User ID: {user_id}")
        print(f"Input File Name: {input_file_name}")
        print(f"S3 Bucket: {s3_inputs_bucket}")
        print(f"S3 Key of Input File: {s3_key_input_file}")
        print(f"Submit Time: {submit_time}")
        print(f"Job Status: {job_status}")
        print("*******************")

        # Optional: process each message based on your business logic
        # Get the input file S3 object and copy it to a local file
        # Initialize S3 client
        s3_client = boto3.client('s3', region_name = config['ann']['AWS_REGION_NAME'], config=Config(signature_version='s3v4'))

        # Get the download path
        current_path = config['ann']['CURRENT_PATH']
        download_path = os.path.join(current_path, user_id, job_id)
        
        # Create the directory
        try:
            os.makedirs(download_path, exist_ok=True)  # exist_ok=True allows the directory to be created even if it already exists
            print(f"Directory created: {download_path}")
        except OSError as e:
            print(f"Failed to create directory {download_path}: {e}")

        # Download the input file
        if s3_key_input_file:
            local_filename = os.path.join(download_path, os.path.basename(input_file_name))
            print(f"Local file name: {local_filename}")
            try:
                s3_client.download_file(s3_inputs_bucket, s3_key_input_file, local_filename)
                print(f"File downloaded successfully: {download_path}")
            except Exception as e:
                print(f"Failed to download file: {str(e)}")
        else:
            print("No file specified")
        
        # Launch annotation job as a background process
        # Define the command to run
        command = ['python', 'run.py', local_filename]

        try:
            # Attempt to spawn the annotator subprocess
            subprocess.Popen(command)
        except Exception as e:
            # Handle error to launch the annotator job
            print(f"Failed to launch the annotator job: {str(e)}")
        
        # Return response to notify user of successful submission
        dynamo = boto3.resource('dynamodb')
        table = dynamo.Table(config['ann']['AWS_DYNAMODB_ANNOTATIONS_TABLE'])
        # Reference: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateItem.html
        response = table.update_item(
            Key={'job_id': job_id},
            UpdateExpression='SET job_status = :status',
            ConditionExpression = 'job_status = :expected_status', # Check if the curent status is 'PENDING'
            ExpressionAttributeValues = {
                ':status': 'RUNNING',
                ':expected_status': 'PENDING'
            },
            ReturnValues='UPDATED_NEW'
        )

        print("*******************")
        print(response)
        print(f"Successfully updated job ID {job_id} to dynamoDB")
        # Delete the message from the queue, if job was successfully submitted
        # Reference: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_DeleteMessage.html
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=message['ReceiptHandle']
        )
        print("Message deleted")

    else:
        print("No messages in queue.")
