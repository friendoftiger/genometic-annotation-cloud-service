import os
import shutil
import time
import uuid

from werkzeug.utils import secure_filename

from gas import app, db
from models import AnnotationJob, Profile


def ensure_local_database():
  os.makedirs(app.config['DATA_DIR'], exist_ok=True)
  db.create_all()


def ensure_dev_profile():
  profile = Profile.query.filter_by(identity_id='local-dev-user').first()
  if profile:
    return profile

  profile = Profile(
    identity_id='local-dev-user',
    name='Local Developer',
    email='local@example.com',
    institution='Local Development',
    role='free_user'
  )
  db.session.add(profile)
  db.session.commit()
  return profile


def create_local_job(user_id, upload):
  ensure_local_database()
  job_id = str(uuid.uuid4())
  filename = secure_filename(upload.filename or 'input.vcf')
  job_dir = os.path.join(app.config['DATA_DIR'], 'inputs', user_id, job_id)
  os.makedirs(job_dir, exist_ok=True)
  input_path = os.path.join(job_dir, filename)
  upload.save(input_path)

  job = AnnotationJob(
    job_id=job_id,
    user_id=user_id,
    input_file_name=filename,
    input_file_path=input_path,
    submit_time=int(time.time()),
    job_status='PENDING'
  )
  db.session.add(job)
  db.session.commit()
  return job


def list_jobs(user_id):
  ensure_local_database()
  return AnnotationJob.query.filter_by(user_id=user_id) \
    .order_by(AnnotationJob.submit_time.desc()).all()


def get_job(job_id, user_id=None):
  ensure_local_database()
  query = AnnotationJob.query.filter_by(job_id=job_id)
  if user_id:
    query = query.filter_by(user_id=user_id)
  return query.first()


def next_pending_job():
  ensure_local_database()
  return AnnotationJob.query.filter_by(job_status='PENDING') \
    .order_by(AnnotationJob.submit_time.asc()).first()


def run_annotation(job):
  job.job_status = 'RUNNING'
  db.session.commit()

  result_dir = os.path.join(app.config['DATA_DIR'], 'results', job.user_id, job.job_id)
  os.makedirs(result_dir, exist_ok=True)
  result_path = os.path.join(
    result_dir,
    os.path.splitext(job.input_file_name)[0] + '.annot.vcf')
  log_path = os.path.join(result_dir, job.input_file_name + '.count.log')

  used_real_driver = _try_real_driver(job.input_file_path)
  if used_real_driver:
    generated_result = os.path.splitext(job.input_file_path)[0] + '.annot.vcf'
    generated_log = job.input_file_path + '.count.log'
    if os.path.exists(generated_result):
      shutil.move(generated_result, result_path)
    if os.path.exists(generated_log):
      shutil.move(generated_log, log_path)

  if not os.path.exists(result_path):
    _write_demo_result(job.input_file_path, result_path)
  if not os.path.exists(log_path):
    _write_demo_log(log_path, used_real_driver)

  job.result_file_path = result_path
  job.log_file_path = log_path
  job.complete_time = int(time.time())
  job.job_status = 'COMPLETED'
  db.session.commit()
  return job


def archive_expired_free_results(retention_seconds=None):
  ensure_local_database()
  retention_seconds = retention_seconds or app.config['FREE_USER_DATA_RETENTION']
  cutoff = int(time.time()) - retention_seconds
  jobs = AnnotationJob.query.filter(
    AnnotationJob.job_status == 'COMPLETED',
    AnnotationJob.complete_time < cutoff,
    AnnotationJob.result_file_path.isnot(None),
    AnnotationJob.archive_file_path.is_(None)
  ).all()

  archived = 0
  for job in jobs:
    profile = Profile.query.filter_by(identity_id=job.user_id).first()
    if profile and profile.role != 'free_user':
      continue
    archive_dir = os.path.join(app.config['DATA_DIR'], 'archive', job.user_id, job.job_id)
    os.makedirs(archive_dir, exist_ok=True)
    archive_path = os.path.join(archive_dir, os.path.basename(job.result_file_path))
    shutil.move(job.result_file_path, archive_path)
    job.archive_file_path = archive_path
    job.result_file_path = None
    archived += 1

  db.session.commit()
  return archived


def restore_user_archives(user_id):
  ensure_local_database()
  jobs = AnnotationJob.query.filter_by(user_id=user_id).filter(
    AnnotationJob.archive_file_path.isnot(None),
    AnnotationJob.result_file_path.is_(None)
  ).all()

  restored = 0
  for job in jobs:
    result_dir = os.path.join(app.config['DATA_DIR'], 'results', job.user_id, job.job_id)
    os.makedirs(result_dir, exist_ok=True)
    result_path = os.path.join(result_dir, os.path.basename(job.archive_file_path))
    shutil.move(job.archive_file_path, result_path)
    job.result_file_path = result_path
    job.archive_file_path = None
    restored += 1

  db.session.commit()
  return restored


def _try_real_driver(input_path):
  try:
    import sys
    ann_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, 'ann'))
    if ann_dir not in sys.path:
      sys.path.insert(0, ann_dir)
    import driver
    driver.run(input_path, 'vcf')
    return True
  except Exception as exc:
    app.logger.info(f"Using demo annotation output because AnnTools is unavailable: {exc}")
    return False


def _write_demo_result(input_path, result_path):
  with open(result_path, 'w') as result:
    result.write('## Demo annotation output generated by local mode\n')
    result.write('## Install AnnTools driver to produce real annotations\n')
    with open(input_path) as input_file:
      shutil.copyfileobj(input_file, result)


def _write_demo_log(log_path, used_real_driver):
  with open(log_path, 'w') as log:
    mode = 'real AnnTools driver' if used_real_driver else 'local demo fallback'
    log.write(f'Annotation completed with {mode}.\n')
