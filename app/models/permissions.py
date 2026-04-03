import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class Role(str, enum.Enum):
    USER = 'user'
    VOLUNTEER = 'volunteer'
    NGO_PARTNER = 'ngo_partner'
    ADMIN = 'admin'


class Permission(str, enum.Enum):
    SOS_TRIGGER = 'sos_trigger'
    SOS_VIEW_OWN = 'sos_view_own'
    SOS_VIEW_ALL = 'sos_view_all'
    INCIDENT_UPDATE_OWN = 'incident_update_own'
    INCIDENT_UPDATE_ALL = 'incident_update_all'
    EVIDENCE_UPLOAD = 'evidence_upload'
    EVIDENCE_VIEW_OWN = 'evidence_view_own'
    EVIDENCE_VIEW_ALL = 'evidence_view_all'
    CONTACT_MANAGE = 'contact_manage'
    VOLUNTEER_RESPOND = 'volunteer_respond'
    VOLUNTEER_VIEW_ALL = 'volunteer_view_all'
    VOLUNTEER_MANAGE = 'volunteer_manage'
    NGO_RECEIVE_ALERTS = 'ngo_receive_alerts'
    NGO_VIEW_ANONYMIZED = 'ngo_view_anonymized'
    NGO_MANAGE = 'ngo_manage'
    BLOCKCHAIN_VIEW = 'blockchain_view'
    BLOCKCHAIN_VERIFY = 'blockchain_verify'
    BLOCKCHAIN_ANCHOR = 'blockchain_anchor'
    BLOCKCHAIN_MANAGE = 'blockchain_manage'
    FIR_COMPILE = 'fir_compile'
    FIR_VIEW = 'fir_view'
    ADMIN_USERS = 'admin_users'
    ADMIN_ABUSE = 'admin_abuse'
    ADMIN_DASHBOARD = 'admin_dashboard'
    ADMIN_SETTINGS = 'admin_settings'


ROLE_PERMISSIONS = {
    Role.USER: [
        Permission.SOS_TRIGGER,
        Permission.SOS_VIEW_OWN,
        Permission.EVIDENCE_UPLOAD,
        Permission.EVIDENCE_VIEW_OWN,
        Permission.CONTACT_MANAGE,
        Permission.FIR_COMPILE,
        Permission.FIR_VIEW,
    ],
    Role.VOLUNTEER: [
        Permission.SOS_TRIGGER,
        Permission.SOS_VIEW_OWN,
        Permission.SOS_VIEW_ALL,
        Permission.VOLUNTEER_RESPOND,
        Permission.VOLUNTEER_VIEW_ALL,
        Permission.EVIDENCE_VIEW_ALL,
        Permission.CONTACT_MANAGE,
        Permission.FIR_VIEW,
    ],
    Role.NGO_PARTNER: [
        Permission.SOS_TRIGGER,
        Permission.NGO_RECEIVE_ALERTS,
        Permission.NGO_VIEW_ANONYMIZED,
        Permission.BLOCKCHAIN_VIEW,
        Permission.FIR_VIEW,
    ],
    Role.ADMIN: [
        Permission.SOS_TRIGGER,
        Permission.SOS_VIEW_OWN,
        Permission.SOS_VIEW_ALL,
        Permission.INCIDENT_UPDATE_OWN,
        Permission.INCIDENT_UPDATE_ALL,
        Permission.EVIDENCE_UPLOAD,
        Permission.EVIDENCE_VIEW_OWN,
        Permission.EVIDENCE_VIEW_ALL,
        Permission.CONTACT_MANAGE,
        Permission.VOLUNTEER_RESPOND,
        Permission.VOLUNTEER_VIEW_ALL,
        Permission.VOLUNTEER_MANAGE,
        Permission.NGO_RECEIVE_ALERTS,
        Permission.NGO_VIEW_ANONYMIZED,
        Permission.NGO_MANAGE,
        Permission.BLOCKCHAIN_VIEW,
        Permission.BLOCKCHAIN_VERIFY,
        Permission.BLOCKCHAIN_ANCHOR,
        Permission.BLOCKCHAIN_MANAGE,
        Permission.FIR_COMPILE,
        Permission.FIR_VIEW,
        Permission.ADMIN_USERS,
        Permission.ADMIN_ABUSE,
        Permission.ADMIN_DASHBOARD,
        Permission.ADMIN_SETTINGS,
    ],
}


class UserRole(db.Model):
    __tablename__ = 'user_roles'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    role = db.Column(db.Enum(Role, values_callable=lambda x: [e.value for e in x]), nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    verified_by = db.Column(db.String(36), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = db.relationship('User', backref=db.backref('roles', lazy='dynamic', cascade='all, delete-orphan'))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'role', name='uq_user_role'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'role': self.role.value if self.role else None,
            'is_verified': self.is_verified,
            'is_active': self.is_active,
            'verified_by': self.verified_by,
            'verified_at': self.verified_at.isoformat() if self.verified_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    @staticmethod
    def get_user_roles(user_id: str):
        return UserRole.query.filter_by(user_id=user_id, is_active=True).all()

    @staticmethod
    def has_role(user_id: str, role: Role) -> bool:
        return db.session.query(
            db.exists().where(
                UserRole.user_id == user_id,
                UserRole.role == role,
                UserRole.is_active == True,
            )
        ).scalar()

    @staticmethod
    def get_permissions(user_id: str) -> set:
        permissions = set()
        for user_role in UserRole.get_user_roles(user_id):
            if user_role.role and user_role.role in ROLE_PERMISSIONS:
                permissions.update(ROLE_PERMISSIONS[user_role.role])
        return permissions

    def __repr__(self):
        return f'<UserRole user={self.user_id} role={self.role}>'


class PermissionLog(db.Model):
    __tablename__ = 'permission_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    action = db.Column(db.String(100), nullable=False)
    resource_type = db.Column(db.String(50), nullable=True)
    resource_id = db.Column(db.String(36), nullable=True)
    permission_required = db.Column(db.String(100), nullable=True)
    success = db.Column(db.Boolean, nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    user = db.relationship('User', backref=db.backref('permission_logs', lazy='dynamic'))

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'permission_required': self.permission_required,
            'success': self.success,
            'ip_address': self.ip_address,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<PermissionLog {self.action} user={self.user_id} success={self.success}>'
