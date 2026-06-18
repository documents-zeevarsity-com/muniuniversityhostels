from functools import wraps
from flask import jsonify
from flask_login import current_user


def roles_required(*roles):
    """Restrict a route to users whose role is in `roles`. Must be used
    together with @login_required (or after it) since it relies on
    current_user being authenticated."""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return jsonify({"error": "Authentication required."}), 401
            if current_user.role not in roles:
                return jsonify({"error": "You do not have permission to perform this action."}), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator
