from datetime import date
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from app import db
from app.models import User, Room, RoomType, Booking, Payment, AuditLog
from app.utils import roles_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/dashboard", methods=["GET"])
@login_required
@roles_required("admin", "staff")
def dashboard_stats():
    """Summary numbers for the hostel admin dashboard landing page."""
    total_rooms = Room.query.count()
    occupied_rooms = Room.query.filter_by(status="occupied").count()
    available_rooms = Room.query.filter_by(status="available").count()
    maintenance_rooms = Room.query.filter_by(status="maintenance").count()

    today = date.today()
    todays_checkins = Booking.query.filter(
        Booking.check_in_date == today,
        Booking.booking_status.in_(["confirmed", "checked_in"]),
    ).count()
    todays_checkouts = Booking.query.filter(
        Booking.check_out_date == today,
        Booking.booking_status == "checked_in",
    ).count()

    pending_bookings = Booking.query.filter_by(booking_status="pending").count()

    total_revenue = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.payment_status == "completed")
        .scalar()
    )

    total_guests = User.query.filter_by(role="guest").count()

    occupancy_rate = round((occupied_rooms / total_rooms) * 100, 1) if total_rooms else 0

    return jsonify({
        "total_rooms": total_rooms,
        "occupied_rooms": occupied_rooms,
        "available_rooms": available_rooms,
        "maintenance_rooms": maintenance_rooms,
        "occupancy_rate_percent": occupancy_rate,
        "todays_checkins": todays_checkins,
        "todays_checkouts": todays_checkouts,
        "pending_bookings": pending_bookings,
        "total_revenue": float(total_revenue),
        "total_guests": total_guests,
    }), 200


@admin_bp.route("/users", methods=["GET"])
@login_required
@roles_required("admin")
def list_users():
    role_filter = request.args.get("role")
    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200


@admin_bp.route("/users/<int:user_id>", methods=["GET"])
@login_required
@roles_required("admin")
def get_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"user": user.to_dict()}), 200


@admin_bp.route("/users/<int:user_id>/role", methods=["PUT"])
@login_required
@roles_required("admin")
def update_user_role(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}
    new_role = data.get("role")

    if new_role not in ("guest", "admin", "staff"):
        return jsonify({"error": "role must be one of: guest, admin, staff."}), 400

    if user.user_id == current_user.user_id and new_role != "admin":
        return jsonify({"error": "You cannot demote your own admin account."}), 400

    user.role = new_role
    db.session.add(AuditLog(
        user_id=current_user.user_id,
        action=f"Changed role of user {user_id} to {new_role}",
        table_affected="users",
        record_id=user_id,
    ))
    db.session.commit()

    return jsonify({"message": "User role updated.", "user": user.to_dict()}), 200


@admin_bp.route("/users/<int:user_id>/deactivate", methods=["POST"])
@login_required
@roles_required("admin")
def deactivate_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404

    if user.user_id == current_user.user_id:
        return jsonify({"error": "You cannot deactivate your own account."}), 400

    user.is_active_flag = False
    db.session.add(AuditLog(
        user_id=current_user.user_id,
        action=f"Deactivated user {user_id}",
        table_affected="users",
        record_id=user_id,
    ))
    db.session.commit()

    return jsonify({"message": "User deactivated.", "user": user.to_dict()}), 200


@admin_bp.route("/users/<int:user_id>/activate", methods=["POST"])
@login_required
@roles_required("admin")
def activate_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404

    user.is_active_flag = True
    db.session.commit()

    return jsonify({"message": "User activated.", "user": user.to_dict()}), 200


@admin_bp.route("/rooms-overview", methods=["GET"])
@login_required
@roles_required("admin", "staff")
def rooms_overview():
    """Full room grid with current booking info, useful for a visual hostel map."""
    rooms = Room.query.all()
    today = date.today()

    overview = []
    for room in rooms:
        current_booking = Booking.query.filter(
            Booking.room_id == room.room_id,
            Booking.booking_status == "checked_in",
            Booking.check_in_date <= today,
            Booking.check_out_date > today,
        ).first()

        room_data = room.to_dict()
        room_data["current_guest"] = current_booking.user.full_name if current_booking else None
        room_data["current_booking_id"] = current_booking.booking_id if current_booking else None
        overview.append(room_data)

    return jsonify({"rooms": overview}), 200


@admin_bp.route("/audit-logs", methods=["GET"])
@login_required
@roles_required("admin")
def list_audit_logs():
    limit = request.args.get("limit", default=50, type=int)
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return jsonify({
        "logs": [{
            "log_id": l.log_id,
            "user_id": l.user_id,
            "actor_name": l.user.full_name if l.user else "System",
            "action": l.action,
            "table_affected": l.table_affected,
            "record_id": l.record_id,
            "created_at": l.created_at.isoformat(),
        } for l in logs]
    }), 200


@admin_bp.route("/revenue-report", methods=["GET"])
@login_required
@roles_required("admin", "staff")
def revenue_report():
    """Revenue grouped by payment method, for a simple report/chart."""
    rows = (
        db.session.query(Payment.payment_method, func.sum(Payment.amount), func.count(Payment.payment_id))
        .filter(Payment.payment_status == "completed")
        .group_by(Payment.payment_method)
        .all()
    )
    return jsonify({
        "by_payment_method": [
            {"payment_method": method, "total": float(total), "count": count}
            for method, total, count in rows
        ]
    }), 200
