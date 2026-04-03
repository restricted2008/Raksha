import pytest
import uuid
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope='session')
def app():
    """Create application for testing."""
    app = create_app('testing')
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture(scope='function')
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture(scope='function')
def db(app):
    """Provide clean DB session for each test."""
    with app.app_context():
        yield _db
        _db.session.rollback()
        # Clean all tables
        for table in reversed(_db.metadata.sorted_tables):
            _db.session.execute(table.delete())
        _db.session.commit()


@pytest.fixture
def sample_user(app, db):
    """Create a sample user with the standard USER role (grants sos_trigger, contact_manage, etc.)."""
    from app.models import User
    from app.models.permissions import UserRole, Role
    with app.app_context():
        unique_phone = f"9{uuid.uuid4().int % 10**9:09d}"
        user = User(name='Test User', phone=unique_phone, is_verified=True)
        db.session.add(user)
        db.session.flush()  # get user.id before committing
        user_role = UserRole(user_id=user.id, role=Role.USER, is_active=True, is_verified=True)
        db.session.add(user_role)
        db.session.commit()
        db.session.refresh(user)
        return user


@pytest.fixture
def auth_token(app, sample_user):
    """Generate JWT token for sample user."""
    from flask_jwt_extended import create_access_token
    with app.app_context():
        return create_access_token(identity=sample_user.id)
