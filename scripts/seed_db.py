#!/usr/bin/env python3
"""Seed database with sample data for development."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    User, EmergencyContact, NgoPartner, OrganizationType,
    Incident, IncidentStatus, TriggerType
)
from app.models.permissions import UserRole, Role  # noqa: E402


def seed():
    app = create_app('development')
    with app.app_context():
        db.create_all()

        # ── Sample Users ──
        users = [
            {'name': 'Priya Sharma', 'phone': '9876543210', 'is_verified': True, 'is_admin': True},
            {'name': 'Anita Kumari', 'phone': '9876543212', 'is_verified': True},
            {'name': 'Meera Devi', 'phone': '9876543213', 'is_verified': True},
            {'name': 'Sunita Yadav', 'phone': '9876543214', 'is_verified': False},
        ]

        created_users = []
        for u_data in users:
            if not User.query.filter_by(phone=u_data['phone']).first():
                u = User(**u_data)
                db.session.add(u)
                db.session.flush()
                # Assign role: admin users get ADMIN role, others get USER role
                role = Role.ADMIN if u_data.get('is_admin') else Role.USER
                db.session.add(UserRole(user_id=u.id, role=role, is_active=True, is_verified=True))
                created_users.append(u)
                print(f"  Created user: {u.name} ({u.phone}) [{role.value}]")

        # ── Emergency Contacts for first user ──
        if created_users:
            first_user = created_users[0]
            contacts = [
                {'name': 'Rahul Sharma', 'phone': '9876543211', 'relationship': 'Brother', 'is_primary': True,
                 'email': 'rahul@example.com'},
                {'name': 'Suman Devi', 'phone': '9876543215', 'relationship': 'Mother'},
                {'name': 'Kavita Singh', 'phone': '9876543216', 'relationship': 'Friend'},
                {'name': 'Anjali Mehta', 'phone': '9876543217', 'relationship': 'Colleague'},
                {'name': 'Deepak Sharma', 'phone': '9876543218', 'relationship': 'Father'},
            ]
            for c_data in contacts:
                c = EmergencyContact(user_id=first_user.id, **c_data)
                db.session.add(c)
            print(f"  Added {len(contacts)} emergency contacts for {first_user.name}")

        # ── Sample NGO Partners ──
        ngos = [
            {'name': 'ICRW India', 'email': 'helpline@icrw.org', 'phone': '011-12345678',
             'region': 'Delhi', 'organization_type': OrganizationType.NGO, 'is_verified': True},
            {'name': 'Sakshi Trust', 'email': 'contact@sakshi.org', 'phone': '022-98765432',
             'region': 'Mumbai', 'organization_type': OrganizationType.NGO, 'is_verified': True},
            {'name': 'Legal Aid Society', 'email': 'help@legalaid.org', 'phone': '011-55555555',
             'region': 'Delhi', 'organization_type': OrganizationType.LAWYER, 'is_verified': True},
            {'name': 'Rights Watch India', 'email': 'tips@rightswatch.in',
             'region': 'Bangalore', 'organization_type': OrganizationType.JOURNALIST},
        ]

        for ngo_data in ngos:
            if not NgoPartner.query.filter_by(email=ngo_data['email']).first():
                ngo = NgoPartner(**ngo_data)
                db.session.add(ngo)
                print(f"  Created NGO: {ngo.name}")

        # ── Sample Incidents ──
        incidents_data = [
            {'source_phone': '9876543210', 'trigger_type': TriggerType.MISSED_CALL,
             'status': IncidentStatus.ACTIVE, 'cell_tower_id': 'MH_001',
             'location_zone': 'Andheri, Mumbai', 'latitude': 19.1136, 'longitude': 72.8697},
            {'source_phone': '9876543212', 'trigger_type': TriggerType.APP,
             'status': IncidentStatus.RESOLVED, 'cell_tower_id': 'DL_001',
             'location_zone': 'Connaught Place, Delhi', 'latitude': 28.6315, 'longitude': 77.2167},
            {'source_phone': '9876543213', 'trigger_type': TriggerType.MISSED_CALL,
             'status': IncidentStatus.ACTIVE, 'cell_tower_id': 'KA_001',
             'location_zone': 'MG Road, Bangalore', 'latitude': 12.9756, 'longitude': 77.6099},
            {'source_phone': '9876543210', 'trigger_type': TriggerType.MANUAL,
             'status': IncidentStatus.REVIEWING, 'cell_tower_id': 'TN_001',
             'location_zone': 'T. Nagar, Chennai', 'latitude': 13.0418, 'longitude': 80.2341},
            {'source_phone': '9876543214', 'trigger_type': TriggerType.MISSED_CALL,
             'status': IncidentStatus.FALSE_ALARM, 'cell_tower_id': 'WB_001',
             'location_zone': 'Park Street, Kolkata', 'latitude': 22.5546, 'longitude': 88.3522},
        ]

        for inc_data in incidents_data:
            phone = inc_data['source_phone']
            user = User.query.filter_by(phone=phone).first()
            inc = Incident(user_id=user.id if user else None, **inc_data)
            db.session.add(inc)
        print(f"  Created {len(incidents_data)} sample incidents")

        # ── Initialize Blockchain ──
        try:
            from app.services.blockchain_service import BlockchainService
            BlockchainService.create_genesis_block()
            print("  Blockchain genesis block created")
        except Exception as e:
            print(f"  Blockchain init skipped: {e}")

        db.session.commit()
        print("\nDatabase seeded successfully!")
        print(f"  Users: {User.query.count()}")
        print(f"  Contacts: {EmergencyContact.query.count()}")
        print(f"  NGOs: {NgoPartner.query.count()}")
        print(f"  Incidents: {Incident.query.count()}")


if __name__ == '__main__':
    seed()
