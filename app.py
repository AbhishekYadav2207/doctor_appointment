from flask import Flask
from config import Config
from extensions import db, bcrypt, login_manager

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    # Import routes here to avoid circular imports
    from routes import main_routes
    app.register_blueprint(main_routes)
    
    with app.app_context():
        # Import models to ensure they are registered with SQLAlchemy
        from models import User, DoctorProfile, Appointment
        db.create_all()

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
