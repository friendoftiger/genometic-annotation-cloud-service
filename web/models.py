from gas import db
from sqlalchemy.sql import func

"""Profile
"""
class Profile(db.Model):
  __tablename__ = 'profiles'

  # Globus Auth identity UUID in production; simple string in local dev.
  identity_id = db.Column(db.String(64), primary_key=True)
  name = db.Column(db.String(256))
  email = db.Column(db.String(256))
  institution = db.Column(db.String(256))
  role = db.Column(db.String(32), default="free_user")
  created = db.Column(db.DateTime(timezone=True), server_default=func.now())
  updated = db.Column(db.DateTime(timezone=True), onupdate=func.now())

  def __repr__(self):
    return (f"<Profile(id={self.identity_id}, name={self.name})>")


class AnnotationJob(db.Model):
  __tablename__ = 'annotation_jobs'

  job_id = db.Column(db.String(64), primary_key=True)
  user_id = db.Column(db.String(64), index=True, nullable=False)
  input_file_name = db.Column(db.String(256), nullable=False)
  input_file_path = db.Column(db.String(512), nullable=False)
  result_file_path = db.Column(db.String(512))
  log_file_path = db.Column(db.String(512))
  archive_file_path = db.Column(db.String(512))
  submit_time = db.Column(db.Integer, nullable=False)
  complete_time = db.Column(db.Integer)
  job_status = db.Column(db.String(32), nullable=False, default='PENDING')
  created = db.Column(db.DateTime(timezone=True), server_default=func.now())
  updated = db.Column(db.DateTime(timezone=True), onupdate=func.now())

  def to_dict(self):
    return {
      'job_id': self.job_id,
      'user_id': self.user_id,
      'input_file_name': self.input_file_name,
      'input_file_path': self.input_file_path,
      'result_file_path': self.result_file_path,
      'log_file_path': self.log_file_path,
      'archive_file_path': self.archive_file_path,
      'submit_time': self.submit_time,
      'complete_time': self.complete_time,
      'job_status': self.job_status,
    }

### EOF
