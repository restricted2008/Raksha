from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Register all API blueprints."""
    from .auth import auth_bp
    from .sos import sos_bp
    from .users import users_bp
    from .contacts import contacts_bp
    from .evidence import evidence_bp
    from .dashboard import dashboard_bp
    from .heatmap import heatmap_bp
    from .ngo import ngo_bp
    from .health import health_bp
    from .blockchain import blockchain_bp
    from .fir import blockchain_evidence_bp  # Renamed from fir_bp
    from .views import views_bp
    from .permissions import permissions_bp
    from .simulate import simulate_bp
    from .gov_portal import gov_bp
    from .ngo_portal import ngo_bp as ngo_portal_bp
    from .consumer_portal import consumer_bp
    from .police_portal import police_bp
    from .consumer_api import consumer_api_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(sos_bp, url_prefix='/api/sos')
    app.register_blueprint(users_bp, url_prefix='/api/users')
    app.register_blueprint(contacts_bp, url_prefix='/api/contacts')
    app.register_blueprint(evidence_bp, url_prefix='/api/evidence')
    app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
    app.register_blueprint(heatmap_bp, url_prefix='/api/heatmap')
    app.register_blueprint(ngo_bp, url_prefix='/api/ngo')
    app.register_blueprint(blockchain_bp, url_prefix='/api/blockchain')
    # Blockchain Evidence (renamed from FIR) - Government Portal only
    app.register_blueprint(blockchain_evidence_bp, url_prefix='/api/blockchain-evidence')
    # Backward compatibility: keep /api/fir route with unique name
    app.register_blueprint(blockchain_evidence_bp, url_prefix='/api/fir', name='fir_compat')
    app.register_blueprint(health_bp)
    app.register_blueprint(views_bp)
    app.register_blueprint(permissions_bp, url_prefix='/api/permissions')
    app.register_blueprint(simulate_bp)
    
    # Government & NGO Portals
    app.register_blueprint(gov_bp, url_prefix='/api/gov')
    app.register_blueprint(ngo_portal_bp, url_prefix='/api/ngo-portal')
    
    # Police Portal - Location tracking, nearest station, evidence access
    app.register_blueprint(police_bp, url_prefix='/api/police')
    
    # Consumer API - SOS trigger (000 code only), evidence chain (timestamps/coords)
    app.register_blueprint(consumer_api_bp, url_prefix='/api/consumer')
    
    # Consumer Demo Portal (UI templates)
    app.register_blueprint(consumer_bp, url_prefix='/consumer')
