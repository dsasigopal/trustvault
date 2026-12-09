from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  email = db.Column(db.String(120), unique=True, nullable=False)
  password = db.Column(db.String(200), nullable=False)


class Document(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  title = db.Column(db.String(200), nullable=False)
  filename = db.Column(db.String(200), nullable=False)
  owner_id = db.Column(
      db.Integer, db.ForeignKey("user.id"), nullable=False
  )  # owner
  created_at = db.Column(db.DateTime, default=datetime.utcnow)


class DocumentShare(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
  document_id = db.Column(
      db.Integer, db.ForeignKey("document.id"), nullable=False
  )
  permission = db.Column(
      db.String(20), nullable=False
  )  # 'view' or 'download'


class AuditLog(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  actor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
  action = db.Column(
      db.String(50), nullable=False
  )  # upload, share, revoke, view, download
  document_id = db.Column(
      db.Integer, db.ForeignKey("document.id"), nullable=False
  )
  timestamp = db.Column(db.DateTime, default=datetime.utcnow)