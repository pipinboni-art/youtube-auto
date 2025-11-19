from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)  # store hashed in prod

class ScheduledVideo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    visibility = db.Column(db.String(20), nullable=False, default='public')  # public/private/unlisted
    source_type = db.Column(db.String(20), nullable=False)  # 'local' or 'gdrive'
    source_path = db.Column(db.String(1024), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(50), nullable=False, default='scheduled')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class UploadHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    scheduled_id = db.Column(db.Integer, nullable=True)  # reference if came from scheduled
    title = db.Column(db.String(255))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    video_id = db.Column(db.String(100), nullable=True)
    status = db.Column(db.String(50))
    message = db.Column(db.Text)
