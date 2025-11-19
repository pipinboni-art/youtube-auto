import os
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from models import db, User, ScheduledVideo, UploadHistory
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from youtube_helper import upload_video_to_youtube_local, upload_video_from_gdrive
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'devsecret')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///youtube_auto.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

    db.init_app(app)
    login_manager = LoginManager()
    login_manager.login_view = 'login'
    login_manager.init_app(app)

    # create db + default admin if not exists
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            u = User(username='admin', password='12345')  # in production: hash password
            db.session.add(u)
            db.session.commit()

    @login_manager.user_loader
    def load_user(user_id):
        u = User.query.get(int(user_id))
        if not u:
            return None
        class U(UserMixin):
            pass
        user = U()
        user.id = u.id
        return user

    scheduler = BackgroundScheduler()
    scheduler.start()

    def scheduled_worker():
        with app.app_context():
            now = datetime.utcnow()
            due = ScheduledVideo.query.filter(ScheduledVideo.scheduled_at <= now, ScheduledVideo.status == 'scheduled').all()
            for s in due:
                s.status = 'uploading'
                db.session.commit()
                try:
                    if s.source_type == 'local':
                        local_path = os.path.join(app.config['UPLOAD_FOLDER'], s.source_path)
                        ok, result = upload_video_to_youtube_local(local_path, s.title, s.description, s.visibility)
                    else:
                        ok, result = upload_video_from_gdrive(s.source_path, s.title, s.description, s.visibility)

                    hist = UploadHistory(scheduled_id=s.id, title=s.title,
                                         uploaded_at=datetime.utcnow(),
                                         video_id=result if ok else None,
                                         status='success' if ok else 'failed',
                                         message='' if ok else str(result))
                    db.session.add(hist)
                    # remove scheduled item if uploaded
                    s.status = 'uploaded' if ok else 'failed'
                    db.session.commit()
                except Exception as e:
                    db.session.rollback()
                    hist = UploadHistory(scheduled_id=s.id, title=s.title,
                                         uploaded_at=datetime.utcnow(),
                                         video_id=None,
                                         status='failed', message=str(e))
                    db.session.add(hist)
                    s.status = 'failed'
                    db.session.commit()

    # check every minute
    scheduler.add_job(scheduled_worker, 'interval', seconds=30, id='scheduler_job', replace_existing=True)

    ############ Routes ############
    @app.route('/')
    def index():
        if 'user_id' in request.cookies or current_user.is_authenticated:
            return redirect(url_for('home'))
        return redirect(url_for('login'))

    @app.route('/login', methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            user = User.query.filter_by(username=username).first()
            if user and user.password == password:
                # success
                class U(UserMixin):
                    pass
                u = U()
                u.id = user.id
                login_user(u)
                return redirect(url_for('home'))
            else:
                flash('Username atau password salah.', 'danger')
        return render_template('login.html')

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('Logout berhasil.', 'info')
        return redirect(url_for('login'))

    @app.route('/home', methods=['GET','POST'])
    @login_required
    def home():
        if request.method == 'POST':
            title = request.form.get('title')
            description = request.form.get('description')
            visibility = request.form.get('visibility') or 'public'
            scheduled_at_raw = request.form.get('scheduled_at')
            source_type = request.form.get('source_type')
            if not scheduled_at_raw:
                flash('Pilih tanggal & waktu upload.', 'warning')
                return redirect(url_for('home'))
            scheduled_at = datetime.fromisoformat(scheduled_at_raw)  # expects input type=datetime-local (ISO format)
            if source_type == 'local':
                f = request.files.get('file')
                if not f:
                    flash('Pilih file untuk diupload (lokal).', 'warning')
                    return redirect(url_for('home'))
                filename = secure_filename(f.filename)
                dest = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                f.save(dest)
                source_path = filename
            else:
                source_path = request.form.get('gdrive_url')
                if not source_path:
                    flash('Masukkan URL Google Drive.', 'warning')
                    return redirect(url_for('home'))
            s = ScheduledVideo(
                title=title, description=description, visibility=visibility,
                source_type=source_type, source_path=source_path,
                scheduled_at=scheduled_at
            )
            db.session.add(s)
            db.session.commit()
            flash('Video dijadwalkan.', 'success')
            return redirect(url_for('dijadwalkan'))

        scheduled = ScheduledVideo.query.filter_by(status='scheduled').order_by(ScheduledVideo.scheduled_at).all()
        return render_template('home.html', scheduled=scheduled)

    @app.route('/dijadwalkan')
    @login_required
    def dijadwalkan():
        items = ScheduledVideo.query.order_by(ScheduledVideo.scheduled_at).all()
        return render_template('dijadwalkan.html', items=items)

    @app.route('/history')
    @login_required
    def history():
        items = UploadHistory.query.order_by(UploadHistory.uploaded_at.desc()).all()
        return render_template('history.html', items=items)

    @app.route('/reset_password', methods=['GET','POST'])
    @login_required
    def reset_password():
        if request.method == 'POST':
            new = request.form.get('new_password')
            if not new:
                flash('Masukkan password baru.', 'warning')
                return redirect(url_for('reset_password'))
            user = User.query.filter_by(id=current_user.id).first()
            user.password = new
            db.session.commit()
            flash('Password berhasil diubah.', 'success')
            return redirect(url_for('home'))
        return render_template('reset_password.html')

    @app.route('/uploads/<path:filename>')
    def uploaded_file(filename):
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)))
