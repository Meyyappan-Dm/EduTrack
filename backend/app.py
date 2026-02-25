from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import jwt
import os
from functools import wraps
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch
from io import BytesIO
import json
import uuid

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edutrack.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')
app.config['JWT_EXPIRATION_HOURS'] = 24

# Initialize extensions
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# ============================================
# DATABASE MODELS
# ============================================

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    enrollments = db.relationship('Enrollment', backref='user', lazy=True, cascade='all, delete-orphan')
    certificates = db.relationship('Certificate', backref='user', lazy=True, cascade='all, delete-orphan')
    progress = db.relationship('VideoProgress', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'created_at': self.created_at.isoformat()
        }
    
    def generate_token(self):
        payload = {
            'user_id': self.id,
            'email': self.email,
            'exp': datetime.utcnow() + timedelta(hours=app.config['JWT_EXPIRATION_HOURS'])
        }
        return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')


class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(50), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    emoji = db.Column(db.String(10))
    difficulty = db.Column(db.String(20), nullable=False)  # beginner, intermediate, advanced
    duration = db.Column(db.Integer)  # hours
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    videos = db.relationship('Video', backref='course', lazy=True, cascade='all, delete-orphan')
    enrollments = db.relationship('Enrollment', backref='course', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'slug': self.slug,
            'title': self.title,
            'description': self.description,
            'emoji': self.emoji,
            'difficulty': self.difficulty,
            'duration': self.duration,
            'video_count': len(self.videos)
        }


class Video(db.Model):
    __tablename__ = 'videos'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    duration = db.Column(db.String(20))  # e.g., "1h 30 min"
    video_url = db.Column(db.String(500))
    order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    progress = db.relationship('VideoProgress', backref='video', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'title': self.title,
            'duration': self.duration,
            'video_url': self.video_url,
            'order': self.order
        }


class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'course_id', name='unique_user_course'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'course_id': self.course_id,
            'enrolled_at': self.enrolled_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }


class VideoProgress(db.Model):
    __tablename__ = 'video_progress'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey('videos.id'), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'video_id', name='unique_user_video'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'video_id': self.video_id,
            'completed': self.completed,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }


class Certificate(db.Model):
    __tablename__ = 'certificates'
    
    id = db.Column(db.Integer, primary_key=True)
    cert_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    issued_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_valid = db.Column(db.Boolean, default=True)
    
    # Relationship to course (for getting course title)
    course = db.relationship('Course')
    
    def to_dict(self):
        return {
            'id': self.id,
            'cert_id': self.cert_id,
            'user_id': self.user_id,
            'course_id': self.course_id,
            'course_title': self.course.title,
            'user_name': self.user.name,
            'issued_at': self.issued_at.isoformat(),
            'is_valid': self.is_valid
        }


# ============================================
# AUTHENTICATION HELPERS
# ============================================

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(" ")[1]
            except IndexError:
                return jsonify({'message': 'Invalid token format'}), 401
        
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = User.query.get(data['user_id'])
            if not current_user:
                return jsonify({'message': 'User not found'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Invalid token'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated


# ============================================
# API ROUTES
# ============================================

# Health check
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'message': 'EduTrack API is running'})


# ============================================
# AUTHENTICATION ENDPOINTS
# ============================================

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json()
    
    if not data.get('email') or not data.get('name'):
        return jsonify({'message': 'Email and name are required'}), 400
    
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'message': 'User already exists'}), 409
    
    user = User(
        email=data['email'],
        name=data['name']
    )
    
    if data.get('password'):
        user.set_password(data['password'])
    
    db.session.add(user)
    db.session.commit()
    
    token = user.generate_token()
    
    return jsonify({
        'message': 'User registered successfully',
        'user': user.to_dict(),
        'token': token
    }), 201


@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    
    user = User.query.filter_by(email=data.get('email')).first()
    
    if not user:
        # Create user if doesn't exist (demo mode)
        return register()
    
    if data.get('password') and not user.check_password(data['password']):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    token = user.generate_token()
    
    return jsonify({
        'message': 'Login successful',
        'user': user.to_dict(),
        'token': token
    }), 200


@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_current_user(current_user):
    stats = {
        'certificates_count': len(current_user.certificates),
        'enrollments_count': len(current_user.enrollments),
        'videos_completed': len([p for p in current_user.progress if p.completed])
    }
    
    return jsonify({
        'user': current_user.to_dict(),
        'stats': stats
    }), 200


# ============================================
# COURSE ENDPOINTS
# ============================================

@app.route('/api/courses', methods=['GET'])
def get_courses():
    difficulty = request.args.get('difficulty')
    
    query = Course.query
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    
    courses = query.all()
    
    return jsonify({
        'courses': [course.to_dict() for course in courses]
    }), 200


@app.route('/api/courses/<int:course_id>', methods=['GET'])
def get_course(course_id):
    course = Course.query.get(course_id)
    
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    course_data = course.to_dict()
    course_data['videos'] = [video.to_dict() for video in course.videos]
    
    return jsonify(course_data), 200


# ============================================
# ENROLLMENT ENDPOINTS
# ============================================

@app.route('/api/enrollments', methods=['GET'])
@token_required
def get_enrollments(current_user):
    enrollments = Enrollment.query.filter_by(user_id=current_user.id).all()
    
    enrollment_list = []
    for enrollment in enrollments:
        course = enrollment.course
        videos = Video.query.filter_by(course_id=course.id).all()
        completed_videos = VideoProgress.query.filter_by(
            user_id=current_user.id,
            completed=True
        ).filter(VideoProgress.video_id.in_([v.id for v in videos])).all()
        
        progress_percent = (len(completed_videos) / len(videos) * 100) if videos else 0
        
        enrollment_data = enrollment.to_dict()
        enrollment_data['course'] = course.to_dict()
        enrollment_data['progress'] = progress_percent
        enrollment_list.append(enrollment_data)
    
    return jsonify({'enrollments': enrollment_list}), 200


@app.route('/api/enrollments', methods=['POST'])
@token_required
def enroll_course(current_user):
    data = request.get_json()
    course_id = data.get('course_id')
    
    course = Course.query.get(course_id)
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    existing = Enrollment.query.filter_by(
        user_id=current_user.id,
        course_id=course_id
    ).first()
    
    if existing:
        return jsonify({'message': 'Already enrolled in this course'}), 409
    
    enrollment = Enrollment(
        user_id=current_user.id,
        course_id=course_id
    )
    
    db.session.add(enrollment)
    db.session.commit()
    
    return jsonify({
        'message': 'Enrolled successfully',
        'enrollment': enrollment.to_dict()
    }), 201


# ============================================
# VIDEO PROGRESS ENDPOINTS
# ============================================

@app.route('/api/progress/toggle', methods=['POST'])
@token_required
def toggle_video_progress(current_user):
    data = request.get_json()
    video_id = data.get('video_id')
    
    video = Video.query.get(video_id)
    if not video:
        return jsonify({'message': 'Video not found'}), 404
    
    progress = VideoProgress.query.filter_by(
        user_id=current_user.id,
        video_id=video_id
    ).first()
    
    if progress:
        progress.completed = not progress.completed
        if progress.completed:
            progress.completed_at = datetime.utcnow()
        else:
            progress.completed_at = None
    else:
        progress = VideoProgress(
            user_id=current_user.id,
            video_id=video_id,
            completed=True,
            completed_at=datetime.utcnow()
        )
        db.session.add(progress)
    
    db.session.commit()
    
    # Check if course is completed
    course_id = video.course_id
    course = Course.query.get(course_id)
    videos = Video.query.filter_by(course_id=course_id).all()
    completed_videos = VideoProgress.query.filter_by(
        user_id=current_user.id,
        completed=True
    ).filter(VideoProgress.video_id.in_([v.id for v in videos])).all()
    
    course_completed = len(completed_videos) == len(videos) and len(videos) > 0
    
    if course_completed:
        # Generate certificate
        existing_cert = Certificate.query.filter_by(
            user_id=current_user.id,
            course_id=course_id
        ).first()
        
        if not existing_cert:
            cert_id = f"CERT-ET-{datetime.utcnow().year}-{uuid.uuid4().hex[:8].upper()}"
            certificate = Certificate(
                cert_id=cert_id,
                user_id=current_user.id,
                course_id=course_id
            )
            db.session.add(certificate)
            db.session.commit()
            
            return jsonify({
                'message': 'Course completed and certificate generated!',
                'progress': progress.to_dict(),
                'course_completed': True,
                'certificate': certificate.to_dict()
            }), 200
    
    return jsonify({
        'message': 'Progress updated',
        'progress': progress.to_dict(),
        'course_completed': False
    }), 200


@app.route('/api/progress/<int:course_id>', methods=['GET'])
@token_required
def get_course_progress(current_user, course_id):
    course = Course.query.get(course_id)
    if not course:
        return jsonify({'message': 'Course not found'}), 404
    
    videos = Video.query.filter_by(course_id=course_id).all()
    progress_list = []
    
    for video in videos:
        progress = VideoProgress.query.filter_by(
            user_id=current_user.id,
            video_id=video.id
        ).first()
        
        video_data = video.to_dict()
        video_data['completed'] = progress.completed if progress else False
        progress_list.append(video_data)
    
    total_completed = len([p for p in progress_list if p['completed']])
    progress_percent = (total_completed / len(videos) * 100) if videos else 0
    
    return jsonify({
        'course_id': course_id,
        'videos': progress_list,
        'completed': total_completed,
        'total': len(videos),
        'progress_percent': progress_percent
    }), 200


# ============================================
# CERTIFICATE ENDPOINTS
# ============================================

@app.route('/api/certificates', methods=['GET'])
@token_required
def get_certificates(current_user):
    certificates = Certificate.query.filter_by(user_id=current_user.id).all()
    
    return jsonify({
        'certificates': [cert.to_dict() for cert in certificates]
    }), 200


@app.route('/api/certificates/<int:cert_id>/download', methods=['GET'])
def download_certificate(cert_id):
    certificate = Certificate.query.get(cert_id)
    
    if not certificate:
        return jsonify({'message': 'Certificate not found'}), 404
    
    # Generate PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=36,
        textColor=colors.HexColor('#4f8fff'),
        spaceAfter=30,
        alignment=1  # Center
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=14,
        spaceAfter=12,
        alignment=1
    )
    
    # Build content
    content = []
    
    # Title
    content.append(Paragraph("CERTIFICATE OF COMPLETION", title_style))
    content.append(Spacer(1, 0.5*inch))
    
    # Header line
    content.append(Paragraph("_" * 50, normal_style))
    content.append(Spacer(1, 0.3*inch))
    
    # Message
    content.append(Paragraph(
        f"This is to certify that<br/><br/><b>{certificate.user.name}</b><br/><br/>has successfully completed the course<br/><br/><b>{certificate.course.title}</b>",
        normal_style
    ))
    
    content.append(Spacer(1, 0.5*inch))
    
    # Certificate ID and date
    content.append(Paragraph(
        f"Certificate ID: <b>{certificate.cert_id}</b><br/>Issued on: <b>{certificate.issued_at.strftime('%B %d, %Y')}</b><br/>Valid: <b>{'Yes' if certificate.is_valid else 'No'}</b>",
        normal_style
    ))
    
    # Build PDF
    doc.build(content)
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'{certificate.cert_id}.pdf'
    )


@app.route('/api/certificates/<cert_id>/verify', methods=['GET'])
def verify_certificate(cert_id):
    certificate = Certificate.query.filter_by(cert_id=cert_id).first()
    
    if not certificate:
        return jsonify({'message': 'Certificate not found', 'valid': False}), 404
    
    return jsonify({
        'valid': certificate.is_valid,
        'certificate': certificate.to_dict()
    }), 200


# ============================================
# STATS/DASHBOARD ENDPOINTS
# ============================================

@app.route('/api/stats', methods=['GET'])
@token_required
def get_stats(current_user):
    certificates = len(current_user.certificates)
    enrollments = len(current_user.enrollments)
    videos_completed = len([p for p in current_user.progress if p.completed])
    
    # Calculate average progress
    total_progress = 0
    if enrollments > 0:
        for enrollment in current_user.enrollments:
            videos = Video.query.filter_by(course_id=enrollment.course_id).all()
            completed = len([p for p in current_user.progress 
                           if p.completed and p.video_id in [v.id for v in videos]])
            if videos:
                total_progress += (completed / len(videos))
        avg_progress = (total_progress / enrollments) * 100
    else:
        avg_progress = 0
    
    return jsonify({
        'certificates_count': certificates,
        'enrollments_count': enrollments,
        'videos_completed': videos_completed,
        'average_progress': round(avg_progress, 2)
    }), 200


# ============================================
# INITIALIZATION & DEMO DATA
# ============================================

@app.route('/api/init-demo', methods=['POST'])
def init_demo():
    """Initialize database with demo courses and videos"""
    
    # Check if courses already exist
    if Course.query.first():
        return jsonify({'message': 'Demo data already exists'}), 400
    
    demo_courses = [
        {
            'slug': 'cs50',
            'title': 'CS50: Introduction to Computer Science',
            'emoji': '💻',
            'difficulty': 'beginner',
            'duration': 25,
            'description': 'An introduction to the intellectual enterprises of computer science and the art of programming.',
            'videos': [
                {'title': 'Lecture 0 — Scratch', 'duration': '52 min'},
                {'title': 'Lecture 1 — C Basics', 'duration': '1h 42 min'},
                {'title': 'Lecture 2 — Arrays', 'duration': '1h 18 min'},
                {'title': 'Lecture 3 — Algorithms', 'duration': '1h 35 min'},
            ]
        },
        {
            'slug': 'python101',
            'title': 'Python for Everybody',
            'emoji': '🐍',
            'difficulty': 'beginner',
            'duration': 15,
            'description': 'Learn Python programming from the ground up. Perfect for beginners.',
            'videos': [
                {'title': 'Getting Started with Python', 'duration': '45 min'},
                {'title': 'Variables & Data Types', 'duration': '1h 10 min'},
                {'title': 'Control Flow', 'duration': '55 min'},
            ]
        },
        {
            'slug': 'dsa',
            'title': 'Data Structures & Algorithms',
            'emoji': '⚙️',
            'difficulty': 'intermediate',
            'duration': 20,
            'description': 'Master fundamental building blocks of computer science.',
            'videos': [
                {'title': 'Big O Notation', 'duration': '1h 5 min'},
                {'title': 'Sorting Algorithms', 'duration': '1h 30 min'},
                {'title': 'Search Algorithms', 'duration': '1h 10 min'},
            ]
        },
        {
            'slug': 'webdev',
            'title': 'Web Development Essentials',
            'emoji': '🌐',
            'difficulty': 'beginner',
            'duration': 18,
            'description': 'Build beautiful, responsive websites from scratch.',
            'videos': [
                {'title': 'HTML5 Basics', 'duration': '50 min'},
                {'title': 'CSS Styling', 'duration': '1h 30 min'},
                {'title': 'JavaScript DOM', 'duration': '1h 25 min'},
            ]
        },
        {
            'slug': 'sql',
            'title': 'SQL & Databases',
            'emoji': '🗄️',
            'difficulty': 'intermediate',
            'duration': 12,
            'description': 'Learn SQL and relational databases.',
            'videos': [
                {'title': 'Database Design', 'duration': '55 min'},
                {'title': 'SQL Queries', 'duration': '1h 20 min'},
            ]
        },
        {
            'slug': 'react',
            'title': 'React & Modern JavaScript',
            'emoji': '⚛️',
            'difficulty': 'advanced',
            'duration': 22,
            'description': 'Build interactive user interfaces with React.',
            'videos': [
                {'title': 'React Fundamentals', 'duration': '1h 15 min'},
                {'title': 'Hooks Deep Dive', 'duration': '1h 40 min'},
            ]
        }
    ]
    
    for course_data in demo_courses:
        videos_data = course_data.pop('videos')
        course = Course(**course_data)
        db.session.add(course)
        db.session.flush()  # Get the course ID
        
        for order, video_data in enumerate(videos_data, 1):
            video = Video(
                course_id=course.id,
                title=video_data['title'],
                duration=video_data['duration'],
                order=order
            )
            db.session.add(video)
    
    db.session.commit()
    
    return jsonify({
        'message': 'Demo data initialized successfully',
        'courses_created': len(demo_courses)
    }), 201


# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'message': 'Resource not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({'message': 'Internal server error'}), 500


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
