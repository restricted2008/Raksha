"""
RAKSHA Government Official Model.
Represents government officials (Police, Women & Child Dept, District Admin).
"""
import uuid
import enum
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from ..extensions import db


class GovDepartment(str, enum.Enum):
    """Government department types."""
    POLICE = 'police'
    WOMEN_CHILD = 'women_child'
    DISTRICT_ADMIN = 'district_admin'
    HOME_MINISTRY = 'home_ministry'
    HEALTH = 'health'
    LEGAL = 'legal'


class GovRank(str, enum.Enum):
    """Government official ranks/levels."""
    CONSTABLE = 'constable'
    SUB_INSPECTOR = 'sub_inspector'
    INSPECTOR = 'inspector'
    DSP = 'dsp'
    SP = 'sp'
    DIG = 'dig'
    IG = 'ig'
    OFFICER = 'officer'
    DIRECTOR = 'director'
    SECRETARY = 'secretary'


class GovUser(db.Model):
    """Government official user model with role-based access."""
    __tablename__ = 'gov_users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Personal Info
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    
    # Government Details
    employee_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    department = db.Column(
        db.Enum(GovDepartment, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    rank = db.Column(
        db.Enum(GovRank, values_callable=lambda x: [e.value for e in x]),
        default=GovRank.OFFICER,
        nullable=False
    )
    designation = db.Column(db.String(255), nullable=True)
    
    # Jurisdiction
    state = db.Column(db.String(100), nullable=False)
    district = db.Column(db.String(100), nullable=False)
    station_name = db.Column(db.String(255), nullable=True)  # Police station / office name
    jurisdiction_area = db.Column(db.JSON, nullable=True)  # GeoJSON polygon or list of areas
    
    # Status
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    verified_by = db.Column(db.String(36), nullable=True)  # Admin who verified
    verified_at = db.Column(db.DateTime, nullable=True)
    
    # Permissions
    can_view_incidents = db.Column(db.Boolean, default=True, nullable=False)
    can_update_status = db.Column(db.Boolean, default=True, nullable=False)
    can_assign_cases = db.Column(db.Boolean, default=False, nullable=False)
    can_view_evidence = db.Column(db.Boolean, default=True, nullable=False)
    can_download_reports = db.Column(db.Boolean, default=True, nullable=False)
    can_manage_responders = db.Column(db.Boolean, default=False, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    
    # Session tracking
    last_login = db.Column(db.DateTime, nullable=True)
    last_login_ip = db.Column(db.String(45), nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def set_password(self, password):
        """Hash and set password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify password against hash."""
        return check_password_hash(self.password_hash, password)

    def to_dict(self, include_sensitive=False):
        """Serialize government user."""
        data = {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'employee_id': self.employee_id,
            'department': self.department.value if self.department else None,
            'rank': self.rank.value if self.rank else None,
            'designation': self.designation,
            'state': self.state,
            'district': self.district,
            'station_name': self.station_name,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'is_admin': self.is_admin,
            'permissions': {
                'can_view_incidents': self.can_view_incidents,
                'can_update_status': self.can_update_status,
                'can_assign_cases': self.can_assign_cases,
                'can_view_evidence': self.can_view_evidence,
                'can_download_reports': self.can_download_reports,
                'can_manage_responders': self.can_manage_responders,
            },
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_sensitive:
            data['jurisdiction_area'] = self.jurisdiction_area
        return data

    def __repr__(self):
        return f'<GovUser {self.employee_id} - {self.name}>'


class GovCaseAssignment(db.Model):
    """Track case assignments to government officials."""
    __tablename__ = 'gov_case_assignments'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = db.Column(db.String(36), db.ForeignKey('incidents.id'), nullable=False, index=True)
    gov_user_id = db.Column(db.String(36), db.ForeignKey('gov_users.id'), nullable=False, index=True)
    assigned_by = db.Column(db.String(36), nullable=True)  # Who assigned
    
    status = db.Column(db.String(50), default='assigned', nullable=False)  # assigned, in_progress, completed, transferred
    priority = db.Column(db.String(20), default='normal', nullable=False)  # low, normal, high, critical
    notes = db.Column(db.Text, nullable=True)
    
    assigned_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    incident = db.relationship('Incident', backref='gov_assignments')
    gov_user = db.relationship('GovUser', backref='case_assignments')

    def to_dict(self):
        return {
            'id': self.id,
            'incident_id': self.incident_id,
            'gov_user_id': self.gov_user_id,
            'status': self.status,
            'priority': self.priority,
            'notes': self.notes,
            'assigned_at': self.assigned_at.isoformat() if self.assigned_at else None,
            'accepted_at': self.accepted_at.isoformat() if self.accepted_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }


class GovActionLog(db.Model):
    """Audit log for government portal actions."""
    __tablename__ = 'gov_action_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    gov_user_id = db.Column(db.String(36), db.ForeignKey('gov_users.id'), nullable=False, index=True)
    action = db.Column(db.String(100), nullable=False)  # login, view_incident, update_status, etc.
    resource_type = db.Column(db.String(50), nullable=True)  # incident, evidence, report
    resource_id = db.Column(db.String(36), nullable=True)
    details = db.Column(db.JSON, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    gov_user = db.relationship('GovUser', backref='action_logs')

    def to_dict(self):
        return {
            'id': self.id,
            'gov_user_id': self.gov_user_id,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'details': self.details,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
