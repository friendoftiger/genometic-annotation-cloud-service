import sys
import time
import driver
import boto3
import os
import shutil
import json
from botocore.client import Config

# Get util configuration
from configparser import ConfigParser
config = ConfigParser(os.environ)
config.read(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'ann_config.ini'))

"""A rudimentary timer for coarse-grained profiling
"""
class Timer(object):
  def __init__(self, verbose=True):
    self.verbose = verbose

  def __enter__(self):
    self.start = time.time()
    return self

  def __exit__(self, *args):
    self.end = time.time()
    self.secs = self.end - self.start
    if self.verbose:
      print(f"Approximate runtime: {self.secs:.2f} seconds")

if __name__ == '__main__':
        # Call the AnnTools pipeline
        if len(sys.argv) > 1:
                with Timer():
                        driver.run(sys.argv[1], 'vcf')

                        print(f"Arg: {sys.argv[1]}")

                        # Add code to save results and log files to S3 results bucket
                        # 1. Upload the results file
                        result_file = sys.argv[1].rsplit('.', 1)[0] + '.annot.vcf'
                        log_file = sys.argv[1] + '.count.log'

                        # 2. Upload the log file
                        results_bucket = config['run']['RESULT_BUCKET']

                        parts = sys.argv[1].split('/')
                        job_id = parts[-2]
                        user_id = parts[-3]

                        result_file_key = f"{config['run']['HOST']}/{user_id}/{job_id}/{os.path.basename(result_file)}"
                        log_file_key = f"{config['run']['HOST']}/{user_id}/{job_id}/{os.path.basename(log_file)}"

                        s3_client = boto3.client('s3', region_name = config['run']['AWS_REGION_NAME'], config=Config(signature_version='s3v4'))
                        s3_client.upload_file(result_file, results_bucket, result_file_key)
                        s3_client.upload_file(log_file, results_bucket, log_file_key)

                        print("Results and logs uploaded successfully.")
          
                        # 3. Clean up local job files
                        path = f"{config['run']['FILE_PATH']}/{user_id}/{job_id}"
                        try:
                          shutil.rmtree(path)
                          print(f"Directory {path} deleted successfully.")
                        except Exception as e:
                          print(f"Failed to delete directory {path}: {e}")

                        # Update DynamoDB to mark the job as completed
                        dynamo = boto3.resource('dynamodb')
                        table = dynamo.Table(config['run']['AWS_DYNAMODB_ANNOTATIONS_TABLE'])
                        response = table.update_item(
                            Key={'job_id': job_id},
                            UpdateExpression="""
                            SET s3_results_bucket = :results_bucket, 
                                s3_key_result_file = :key_result_file, 
                                s3_key_log_file = :key_log_file,  
                                complete_time = :complete_time,
                                job_status = :status""",
                            ConditionExpression = 'job_status = :expected_status', # Check if the curent status is 'RUNNING'
                            ExpressionAttributeValues = {
                                ':results_bucket': results_bucket,
                                ':key_result_file': result_file_key,
                                ':key_log_file': log_file_key,
                                ':complete_time': str(int(time.time())),
                                ':status': 'COMPLETED',
                                ':expected_status': 'RUNNING'
                            },
                            ReturnValues='UPDATED_NEW'
                        )
                        
                        print("*******************")
                        print(response)
                        print(f"Successfully updated job ID {job_id}")

                        # Send notification to SNS
                        sns = boto3.client('sns')
                        sns_arn = config['run']['AWS_SNS_JOB_COMPLETE_TOPIC']
                        sns.publish(
                            TopicArn=sns_arn, 
                            Message=json.dumps(response),
                        )
                        print(f"Successfully send completed job ID {job_id} to SNS")

                        # Send to Glacier Arichive SNS

                        sns1 = boto3.client('sns')
                        sns_arn1 = config['run']['AWS_SNS_JOB_ARCHIVE_TOPIC']
                        sns1.publish(
                            TopicArn=sns_arn1, 
                            Message=json.dumps(response),
                        )
                        print(f"Successfully send job ID {job_id} to SNS for Glacier Archive")
        else:
             	print("A valid .vcf file must be provided as input to this program.")

### EOF