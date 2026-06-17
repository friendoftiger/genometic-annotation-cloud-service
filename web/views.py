import uuid
import time
import json
from datetime import datetime, timezone

from flask import (abort, flash, redirect, render_template,
  request, send_file, session, url_for)
from gas import app, db
from decorators import authenticated, is_premium
from auth import get_profile, update_profile
from decimal import Decimal
from local_services import (
  archive_expired_free_results,
  create_local_job,
  get_job,
  list_jobs,
  restore_user_archives,
)

"""Start annotation request
Create the required AWS S3 policy document and render a form for
uploading an annotation input file using the policy document.

Note: You are welcome to use this code instead of your own
but you can replace the code below with your own if you prefer.
"""
@app.route('/annotate', methods=['GET'])
@authenticated
def annotate():
  return render_template('annotate.html')


"""Fires off an annotation job
Accepts the S3 redirect GET request, parses it to extract 
required info, saves a job item to the database, and then
publishes a notification for the annotator service.

Note: Update/replace the code below with your own from previous
homework assignments
"""
@app.route('/annotate/job', methods=['POST'])
@authenticated
def create_annotation_job_request():
  upload = request.files.get('file')
  if not upload or not upload.filename:
    flash('Please choose a VCF file to annotate.', 'warning')
    return redirect(url_for('annotate'))

  job = create_local_job(session['primary_identity'], upload)
  return render_template('annotate_confirm.html', job_id=job.job_id)


"""List all annotations for the user
"""
@app.route('/annotations', methods=['GET'])
@authenticated
def annotations_list():
  user_id = session['primary_identity']
  items = [job.to_dict() for job in list_jobs(user_id)]

  # Convert Time
  for job in items:
    job['submit_time'] = time.asctime(time.localtime(float(job['submit_time'])))
  
  return render_template('annotations.html', annotations=items)


@app.route('/annotations/<id>', methods=['GET'])
@authenticated
def annotation_details(id):
  user_id = session['primary_identity']
  job = get_job(id, user_id)
  if not job:
    abort(404)

  annotation = job.to_dict()
  submit_time = time.asctime(time.localtime(float(annotation['submit_time'])))
  annotation['submit_time'] = submit_time
  annotation['input_file_url'] = url_for('download_file', id=id, kind='input')
  
  free_access_expired = False
  if annotation['job_status'] == 'COMPLETED':
    complete_time = int(annotation['complete_time'])
    current_time = int(time.time())
    time_difference = current_time - complete_time
    annotation['complete_time'] = time.asctime(time.gmtime(complete_time))
    if (time_difference > app.config['FREE_USER_DATA_RETENTION']) and session['role'] == 'free_user':
      free_access_expired = True
    elif annotation['archive_file_path'] and not annotation['result_file_path']:
      annotation['restore_message'] = "File is archived. Upgrade to Premium to restore it."
    elif annotation['result_file_path']:
      annotation['result_file_url'] = url_for('download_file', id=id, kind='result')

  return render_template('annotation_details.html', annotation=annotation, free_access_expired=free_access_expired)


"""Display the log file contents for an annotation job
"""
@app.route('/annotations/<id>/log', methods=['GET'])
@authenticated
def annotation_log(id):
  user_id = session.get("primary_identity")
  job = get_job(id, user_id)
  if not job or not job.log_file_path:
    abort(404)
  with open(job.log_file_path) as log_file:
    log_contents = log_file.read()

  return render_template('view_log.html', log_file_contents=log_contents, job_id=id)


@app.route('/annotations/<id>/download/<kind>', methods=['GET'])
@authenticated
def download_file(id, kind):
  job = get_job(id, session.get('primary_identity'))
  if not job:
    abort(404)

  if kind == 'input':
    path = job.input_file_path
  elif kind == 'result':
    path = job.result_file_path
  else:
    abort(404)

  if not path:
    abort(404)
  return send_file(path, as_attachment=True)
  

"""Subscription management handler
"""
@app.route('/subscribe', methods=['GET', 'POST'])
@authenticated
def subscribe():
  if (request.method == 'GET'):
    # Display form to get subscriber credit card info
    if (session.get('role') == "free_user"):
      return render_template('subscribe.html')
    else:
      return redirect(url_for('profile'))

  elif (request.method == 'POST'):
    # Update user role to allow access to paid features
    update_profile(
      identity_id=session['primary_identity'],
      role="premium_user"
    )

    # Update role in the session
    session['role'] = "premium_user"

    # Request restoration of the user's data from Glacier
    restored = restore_user_archives(session['primary_identity'])
    if restored:
      flash(f'Restored {restored} archived result file(s).', 'success')
    # Display confirmation page
    return render_template('subscribe_confirm.html') 


"""Reset subscription
"""
@app.route('/unsubscribe', methods=['GET'])
@authenticated
def unsubscribe():
  # Hacky way to reset the user's role to a free user; simplifies testing
  update_profile(
    identity_id=session['primary_identity'],
    role="free_user"
  )
  return redirect(url_for('profile'))


"""DO NOT CHANGE CODE BELOW THIS LINE
*******************************************************************************
"""

"""Home page
"""
@app.route('/', methods=['GET'])
def home():
  return render_template('home.html')

"""Login page; send user to Globus Auth
"""
@app.route('/login', methods=['GET'])
def login():
  app.logger.info(f"Login attempted from IP {request.remote_addr}")
  # If user requested a specific page, save it session for redirect after auth
  if (request.args.get('next')):
    session['next'] = request.args.get('next')
  return redirect(url_for('authcallback'))

"""404 error handler
"""
@app.errorhandler(404)
def page_not_found(e):
  return render_template('error.html', 
    title='Page not found', alert_level='warning',
    message="The page you tried to reach does not exist. \
      Please check the URL and try again."
    ), 404

"""403 error handler
"""
@app.errorhandler(403)
def forbidden(e):
  return render_template('error.html',
    title='Not authorized', alert_level='danger',
    message="You are not authorized to access this page. \
      Please sign in with an account that has access to this resource."
    ), 403

"""405 error handler
"""
@app.errorhandler(405)
def not_allowed(e):
  return render_template('error.html',
    title='Not allowed', alert_level='warning',
    message="You attempted an operation that is not allowed for this resource."
    ), 405

"""500 error handler
"""
@app.errorhandler(500)
def internal_error(error):
  return render_template('error.html',
    title='Server error', alert_level='danger',
    message="The server encountered an error and could \
      not process your request."
    ), 500

### EOF
