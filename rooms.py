from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Room, RoomType, Booking
from app.utils import roles_required

rooms_bp = Blueprint("rooms", __name__)


def _parse_date(value, field_name):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid date in YYYY-MM-DD format.")


@rooms_bp.route("/types", methods=["GET"])
def list_room_types():
    """Public: list all room types/categories for the booking page."""
    room_types = RoomType.query.all()
    return jsonify({"room_types": [rt.to_dict() for rt in room_types]}), 200


@rooms_bp.route("/", methods=["GET"])
def list_rooms():
    """Public: list rooms, optionally filtered by status or room type."""
    status = request.args.get("status")
    room_type_id = request.args.get("room_type_id", type=int)

    query = Room.query
    if status:
        query = query.filter_by(status=status)
    if room_type_id:
        query = query.filter_by(room_type_id=room_type_id)

    rooms = query.all()
    return jsonify({"rooms": [r.to_dict() for r in rooms]}), 200


@rooms_bp.route("/<int:room_id>", methods=["GET"])
def get_room(room_id):
    room = Room.query.get(room_id)
    if not room:
        return jsonify({"error": "Room not found."}), 404
    return jsonify({"room": room.to_dict()}), 200


@rooms_bp.route("/availability", methods=["GET"])
def check_availability():
    """Public: returns rooms that are free for a given date range,
    optionally filtered by room type. Used by the booking calendar/search."""
    check_in = request.args.get("check_in")
    check_out = request.args.get("check_out")
    room_type_id = request.args.get("room_type_id", type=int)

    if not check_in or not check_out:
        return jsonify({"error": "check_in and check_out query params are required (YYYY-MM-DD)."}), 400

    try:
        check_in_date = _parse_date(check_in, "check_in")
        check_out_date = _parse_date(check_out, "check_out")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    if check_out_date <= check_in_date:
        return jsonify({"error": "check_out must be after check_in."}), 400

    # Subquery: rooms that have an overlapping, non-cancelled booking
    overlapping_room_ids = db.session.query(Booking.room_id).filter(
        Booking.booking_status.in_(["pending", "confirmed", "checked_in"]),
        Booking.check_in_date < check_out_date,
        Booking.check_out_date > check_in_date,
    )

    query = Room.query.filter(
        Room.status != "maintenance",
        ~Room.room_id.in_(overlapping_room_ids),
    )
    if room_type_id:
        query = query.filter(Room.room_type_id == room_type_id)

    available_rooms = query.all()

    return jsonify({
        "check_in": check_in_date.isoformat(),
        "check_out": check_out_date.isoformat(),
        "available_rooms": [r.to_dict() for r in available_rooms],
        "count": len(available_rooms),
    }), 200


# ---------------------------------------------------------------------
# Admin/staff-only room & room-type management
# ---------------------------------------------------------------------

@rooms_bp.route("/types", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def create_room_type():
    data = request.get_json(silent=True) or {}
    type_name = (data.get("type_name") or "").strip()
    capacity = data.get("capacity")
    price_per_night = data.get("price_per_night")

    if not type_name or capacity is None or price_per_night is None:
        return jsonify({"error": "type_name, capacity, and price_per_night are required."}), 400

    if RoomType.query.filter_by(type_name=type_name).first():
        return jsonify({"error": "A room type with this name already exists."}), 409

    room_type = RoomType(
        type_name=type_name,
        description=data.get("description"),
        capacity=capacity,
        price_per_night=price_per_night,
    )
    db.session.add(room_type)
    db.session.commit()

    return jsonify({"message": "Room type created.", "room_type": room_type.to_dict()}), 201


@rooms_bp.route("/", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def create_room():
    data = request.get_json(silent=True) or {}
    room_number = (data.get("room_number") or "").strip()
    room_type_id = data.get("room_type_id")

    if not room_number or not room_type_id:
        return jsonify({"error": "room_number and room_type_id are required."}), 400

    if not RoomType.query.get(room_type_id):
        return jsonify({"error": "Invalid room_type_id."}), 400

    if Room.query.filter_by(room_number=room_number).first():
        return jsonify({"error": "A room with this number already exists."}), 409

    room = Room(
        room_number=room_number,
        room_type_id=room_type_id,
        floor_number=data.get("floor_number"),
        block_name=data.get("block_name"),
        status=data.get("status", "available"),
        notes=data.get("notes"),
    )
    db.session.add(room)
    db.session.commit()

    return jsonify({"message": "Room created.", "room": room.to_dict()}), 201


@rooms_bp.route("/<int:room_id>", methods=["PUT"])
@login_required
@roles_required("admin", "staff")
def update_room(room_id):
    room = Room.query.get(room_id)
    if not room:
        return jsonify({"error": "Room not found."}), 404

    data = request.get_json(silent=True) or {}

    for field in ("room_number", "floor_number", "block_name", "status", "notes", "room_type_id"):
        if field in data:
            setattr(room, field, data[field])

    db.session.commit()
    return jsonify({"message": "Room updated.", "room": room.to_dict()}), 200


@rooms_bp.route("/<int:room_id>", methods=["DELETE"])
@login_required
@roles_required("admin")
def delete_room(room_id):
    room = Room.query.get(room_id)
    if not room:
        return jsonify({"error": "Room not found."}), 404

    if Booking.query.filter_by(room_id=room_id).filter(
        Booking.booking_status.in_(["pending", "confirmed", "checked_in"])
    ).first():
        return jsonify({"error": "Cannot delete a room with active bookings."}), 409

    db.session.delete(room)
    db.session.commit()
    return jsonify({"message": "Room deleted."}), 200
