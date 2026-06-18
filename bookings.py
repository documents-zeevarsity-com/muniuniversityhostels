from datetime import datetime, date
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Booking, Room, RoomType, AuditLog
from app.utils import roles_required

bookings_bp = Blueprint("bookings", __name__)


def _parse_date(value, field_name):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid date in YYYY-MM-DD format.")


def _room_is_available(room_id, check_in_date, check_out_date, exclude_booking_id=None):
    query = Booking.query.filter(
        Booking.room_id == room_id,
        Booking.booking_status.in_(["pending", "confirmed", "checked_in"]),
        Booking.check_in_date < check_out_date,
        Booking.check_out_date > check_in_date,
    )
    if exclude_booking_id:
        query = query.filter(Booking.booking_id != exclude_booking_id)
    return query.first() is None


@bookings_bp.route("/", methods=["POST"])
@login_required
def create_booking():
    data = request.get_json(silent=True) or {}

    room_id = data.get("room_id")
    check_in = data.get("check_in_date")
    check_out = data.get("check_out_date")
    num_guests = data.get("num_guests", 1)
    special_requests = data.get("special_requests")

    if not room_id or not check_in or not check_out:
        return jsonify({"error": "room_id, check_in_date, and check_out_date are required."}), 400

    try:
        check_in_date = _parse_date(check_in, "check_in_date")
        check_out_date = _parse_date(check_out, "check_out_date")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    if check_out_date <= check_in_date:
        return jsonify({"error": "check_out_date must be after check_in_date."}), 400

    if check_in_date < date.today():
        return jsonify({"error": "check_in_date cannot be in the past."}), 400

    room = Room.query.get(room_id)
    if not room:
        return jsonify({"error": "Room not found."}), 404

    if room.status == "maintenance":
        return jsonify({"error": "This room is currently under maintenance and cannot be booked."}), 409

    if not _room_is_available(room_id, check_in_date, check_out_date):
        return jsonify({"error": "This room is not available for the selected dates."}), 409

    if num_guests > room.room_type.capacity:
        return jsonify({
            "error": f"This room type only accommodates up to {room.room_type.capacity} guest(s)."
        }), 400

    nights = (check_out_date - check_in_date).days
    total_amount = float(room.room_type.price_per_night) * nights

    booking = Booking(
        user_id=current_user.user_id,
        room_id=room_id,
        check_in_date=check_in_date,
        check_out_date=check_out_date,
        num_guests=num_guests,
        total_amount=total_amount,
        special_requests=special_requests,
        booking_status="pending",
    )
    db.session.add(booking)
    db.session.commit()

    return jsonify({"message": "Booking created.", "booking": booking.to_dict()}), 201


@bookings_bp.route("/", methods=["GET"])
@login_required
def list_bookings():
    """Guests see only their own bookings. Admin/staff can see all,
    and may filter by status or user_id."""
    status = request.args.get("status")

    if current_user.role in ("admin", "staff"):
        query = Booking.query
        user_id_filter = request.args.get("user_id", type=int)
        if user_id_filter:
            query = query.filter_by(user_id=user_id_filter)
    else:
        query = Booking.query.filter_by(user_id=current_user.user_id)

    if status:
        query = query.filter_by(booking_status=status)

    bookings = query.order_by(Booking.created_at.desc()).all()
    return jsonify({"bookings": [b.to_dict() for b in bookings]}), 200


@bookings_bp.route("/<int:booking_id>", methods=["GET"])
@login_required
def get_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if current_user.role not in ("admin", "staff") and booking.user_id != current_user.user_id:
        return jsonify({"error": "You do not have permission to view this booking."}), 403

    return jsonify({"booking": booking.to_dict()}), 200


@bookings_bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if current_user.role not in ("admin", "staff") and booking.user_id != current_user.user_id:
        return jsonify({"error": "You do not have permission to cancel this booking."}), 403

    if booking.booking_status in ("checked_out", "cancelled"):
        return jsonify({"error": f"Booking is already {booking.booking_status} and cannot be cancelled."}), 409

    booking.booking_status = "cancelled"
    db.session.commit()

    return jsonify({"message": "Booking cancelled.", "booking": booking.to_dict()}), 200


# ---------------------------------------------------------------------
# Admin/staff-only status transitions
# ---------------------------------------------------------------------

@bookings_bp.route("/<int:booking_id>/confirm", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def confirm_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if booking.booking_status != "pending":
        return jsonify({"error": "Only pending bookings can be confirmed."}), 409

    booking.booking_status = "confirmed"
    db.session.commit()

    return jsonify({"message": "Booking confirmed.", "booking": booking.to_dict()}), 200


@bookings_bp.route("/<int:booking_id>/check-in", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def check_in_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if booking.booking_status != "confirmed":
        return jsonify({"error": "Only confirmed bookings can be checked in."}), 409

    booking.booking_status = "checked_in"
    booking.room.status = "occupied"
    db.session.commit()

    return jsonify({"message": "Guest checked in.", "booking": booking.to_dict()}), 200


@bookings_bp.route("/<int:booking_id>/check-out", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def check_out_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if booking.booking_status != "checked_in":
        return jsonify({"error": "Only checked-in bookings can be checked out."}), 409

    booking.booking_status = "checked_out"
    booking.room.status = "available"
    db.session.commit()

    return jsonify({"message": "Guest checked out.", "booking": booking.to_dict()}), 200
