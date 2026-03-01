#!/usr/bin/env python3
"""Seed database with sample data for development."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app
from app.extensions import db
from app.models import User, EmergencyContact, NgoPartner, OrganizationType


def seed():
    app = create_app('development')
    with app.app_context():
        db.create_all()

        # Sample users
        if not User.query.filter_by(phone='9876543210').first():
            u = User(name='Priya Sharma', phone='9876543210', is_verified=True)
            db.session.add(u)
            db.session.flush()
            c = EmergencyContact(user_id=u.id, name='Rahul Sharma', phone='9876543211',
                                  relationship='Brother', is_primary=True)
            db.session.add(c)
            print(f"Created user: {u.phone}")

        # Sample NGO
        if not NgoPartner.query.filter_by(email='helpline@icrw.org').first():
            ngo = NgoPartner(name='ICRW India', email='helpline@icrw.org',
                              phone='011-12345678', region='Delhi',
                              organization_type=OrganizationType.NGO, is_verified=True)
            db.session.add(ngo)
            print("Created NGO partner")

        db.session.commit()
        print("Database seeded successfully.")


if __name__ == '__main__':
    seed()
