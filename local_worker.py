import os
import sys
import time

project_root = os.path.abspath(os.path.dirname(__file__))
web_dir = os.path.join(project_root, 'web')
if web_dir not in sys.path:
  sys.path.insert(0, web_dir)

os.environ.setdefault('GAS_SETTINGS', 'config.DevelopmentConfig')

from gas import app
from local_services import (
  archive_expired_free_results,
  next_pending_job,
  run_annotation,
)


def run_once():
  with app.app_context():
    job = next_pending_job()
    if not job:
      return False
    print(f"Running annotation job {job.job_id} for {job.input_file_name}")
    run_annotation(job)
    archive_expired_free_results()
    print(f"Completed annotation job {job.job_id}")
    return True


if __name__ == '__main__':
  once = '--once' in sys.argv
  while True:
    processed = run_once()
    if once:
      break
    if not processed:
      time.sleep(5)
