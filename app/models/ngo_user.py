"""
RAKSHA NGO User Model.
Represents NGO staff members with organization-level authentication.
"""
import uuid
import enum
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from ..extensions import db


class NgoServiceType(str, enum.Enum):
    """Types of services NGOs provide."""
    SHELTER = 'shelter'
    LEGAL_AID = 'legal_aid'
    COUNSELING = 'counseling'
    MEDICAL = 'medical'
    REHABILITATION = 'rehabilitation'
    ADVOCACY = 'advocacy'
    EMERGENCY_RESPONSE = 'emergency_response'
    EDUCATION = 'education'
    LIVELIHOOD = 'livelihood'


class NgoUserRole(str, enum.Enum):
    """Roles within an NGO."""
    ADMIN = 'admin'
    COORDINATOR = 'coordinator'
    FIELD_WORKER = 'field_worker'
    COUNSELOR = 'counselor'
    VOLUNTEER_MANAGER = 'volunteer_manager'
    LEGAL_OFFICER = 'legal_officer'


class NgoOrganization(db.Model):
    """NGO Organization master record."""
    __tablename__ = 'ngo_organizations'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Organization Details
    name = db.Column(db.String(255), nullable=False)
    registration_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    website = db.Column(db.String(255), nullable=True)
    
    # Address
    address = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(100), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    
    # Coverage
    coverage_states = db.Column(db.JSON, nullable=True)  # List of states covered
    coverage_districts = db.Column(db.JSON, nullable=True)  # List of districts covered
    
    # Services
    services = db.Column(db.JSON, nullable=True)  # List of NgoServiceType values
    has_shelter = db.Column(db.Boolean, default=False)
    shelter_capacity = db.Column(db.Integer, nullable=True)
    has_24x7_helpline = db.Column(db.Boolean, default=False)
    helpline_number = db.Column(db.String(20), nullable=True)
    
    # Verification
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    verified_by = db.Column(db.String(36), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    verification_documents = db.Column(db.JSON, nullable=True)  # List of document URLs
    
    # Status
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    
    # Stats
    total_cases_handled = db.Column(db.Integer, default=0)
    active_cases = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    users = db.relationship('NgoUser', backref='organization', lazy='dynamic')
    interventions = db.relationship('NgoIntervention', backref='organization', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'registration_number': self.registration_number,
            'email': self.email,
            'phone': self.phone,
            'website': self.website,
            'address': self.address,
            'city': self.city,
            'state': self.state,
            'pincode': self.pincode,
            'coverage_states': self.coverage_states,
            'coverage_districts': self.coverage_districts,
            'services': self.services,
            'has_shelter': self.has_shelter,
            'shelter_capacity': self.shelter_capacity,
            'has_24x7_helpline': self.has_24x7_helpline,
            'helpline_number': self.helpline_number,
            'is_verified': self.is_verified,
            'is_active': self.is_active,
            'total_cases_handled': self.total_cases_handled,
            'active_cases': self.active_cases,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<NgoOrganization {self.name}>'


class NgoUser(db.Model):
    """NGO staff member user model."""
    __tablename__ = 'ngo_users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Personal Info
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    
    # Organization Link
    organization_id = db.Column(db.String(36), db.ForeignKey('ngo_organizations.id'), nullable=False, index=True)
    
    # Role & Permissions
    role = db.Column(
        db.Enum(NgoUserRole, values_callable=lambda x: [e.value for e in x]),
        default=NgoUserRole.FIELD_WORKER,
        nullable=False
    )
    designation = db.Column(db.String(255), nullable=True)
    
    # Permissions
    can_view_cases = db.Column(db.Boolean, default=True, nullable=False)
    can_accept_cases = db.Column(db.Boolean, default=True, nullable=False)
    can_update_interventions = db.Column(db.Boolean, default=True, nullable=False)
    can_manage_volunteers = db.Column(db.Boolean, default=False, nullable=False)
    can_view_reports = db.Column(db.Boolean, default=True, nullable=False)
    can_manage_org = db.Column(db.Boolean, default=False, nullable=False)
    is_org_admin = db.Column(db.Boolean, default=False, nullable=False)
    
    # Status
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    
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

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'organization_id': self.organization_id,
            'organization_name': self.organization.name if self.organization else None,
            'role': self.role.value if self.role else None,
            'designation': self.designation,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'is_org_admin': self.is_org_admin,
            'permissions': {
                'can_view_cases': self.can_view_cases,
                'can_accept_cases': self.can_accept_cases,
                'can_update_interventions': self.can_update_interventions,
                'can_manage_volunteers': self.can_manage_volunteers,
                'can_view_reports': self.can_view_reports,
                'can_manage_org': self.can_manage_org,
            },
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<NgoUser {self.email}>'


class NgoIntervention(db.Model):
    """Track NGO interventions on incidents."""
    __tablename__ = 'ngo_interventions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Links
    incident_id = db.Column(db.String(36), db.ForeignKey('incidents.id'), nullable=False, index=True)
    organization_id = db.Column(db.String(36), db.ForeignKey('ngo_organizations.id'), nullable=False, index=True)
    assigned_user_id = db.Column(db.String(36), db.ForeignKey('ngo_users.id'), nullable=True)
    
    # Intervention Details
    intervention_type = db.Column(db.String(50), nullable=False)  # shelter, counseling, legal, etc.
    status = db.Column(db.String(50), default='pending', nullable=False)  # pending, accepted, in_progress, completed, referred
    priority = db.Column(db.String(20), default='normal', nullable=False)
    
    # Notes & Updates
    initial_assessment = db.Column(db.Text, nullable=True)
    action_taken = db.Column(db.Text, nullable=True)
    outcome = db.Column(db.Text, nullable=True)
    follow_up_required = db.Column(db.Boolean, default=False)
    follow_up_date = db.Column(db.DateTime, nullable=True)
    
    # Services Provided
    services_provided = db.Column(db.JSON, nullable=True)  # List of services
    referrals_made = db.Column(db.JSON, nullable=True)  # Referrals to other orgs
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    incident = db.relationship('Incident', backref='ngo_interventions')
    assigned_user = db.relationship('NgoUser', backref='interventions')

    def to_dict(self):
        return {
            'id': self.id,
            'incident_id': self.incident_id,
            'organization_id': self.organization_id,
            'organization_name': self.organization.name if self.organization else None,
            'assigned_user_id': self.assigned_user_id,
            'assigned_user_name': self.assigned_user.name if self.assigned_user else None,
            'intervention_type': self.intervention_type,
            'status': self.status,
            'priority': self.priority,
            'initial_assessment': self.initial_assessment,
            'action_taken': self.action_taken,
            'outcome': self.outcome,
            'follow_up_required': self.follow_up_required,
            'follow_up_date': self.follow_up_date.isoformat() if self.follow_up_date else None,
            'services_provided': self.services_provided,
            'referrals_made': self.referrals_made,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'accepted_at': self.accepted_at.isoformat() if self.accepted_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }


class NgoActionLog(db.Model):
    """Audit log for NGO portal actions."""
    __tablename__ = 'ngo_action_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ngo_user_id = db.Column(db.String(36), db.ForeignKey('ngo_users.id'), nullable=False, index=True)
    organization_id = db.Column(db.String(36), db.ForeignKey('ngo_organizations.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    resource_type = db.Column(db.String(50), nullable=True)
    resource_id = db.Column(db.String(36), nullable=True)
    details = db.Column(db.JSON, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    ngo_user = db.relationship('NgoUser', backref='action_logs')

    def to_dict(self):
        return {
            'id': self.id,
            'ngo_user_id': self.ngo_user_id,
            'organization_id': self.organization_id,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'details': self.details,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
