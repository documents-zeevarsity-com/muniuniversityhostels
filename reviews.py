from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Review, Booking, RoomType

reviews_bp = Blueprint("reviews", __name__)


@reviews_bp.route("/", methods=["POST"])
@login_required
def create_review():
    data = request.get_json(silent=True) or {}

    booking_id = data.get("booking_id")
    rating = data.get("rating")
    comment = data.get("comment")

    if not booking_id or rating is None:
        return jsonify({"error": "booking_id and rating are required."}), 400

    try:
        rating = int(rating)
    except (TypeError, ValueError):
        return jsonify({"error": "rating must be an integer."}), 400

    if rating < 1 or rating > 5:
        return jsonify({"error": "rating must be between 1 and 5."}), 400

    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if booking.user_id != current_user.user_id:
        return jsonify({"error": "You can only review your own bookings."}), 403

    if booking.booking_status != "checked_out":
        return jsonify({"error": "You can only review a booking after checking out."}), 409

    if booking.review:
        return jsonify({"error": "This booking has already been reviewed."}), 409

    review = Review(
        booking_id=booking_id,
        user_id=current_user.user_id,
        rating=rating,
        comment=comment,
    )
    db.session.add(review)
    db.session.commit()

    return jsonify({"message": "Review submitted.", "review": review.to_dict()}), 201


@reviews_bp.route("/room-type/<int:room_type_id>", methods=["GET"])
def get_reviews_for_room_type(room_type_id):
    """Public: show reviews for a given room type (joins through rooms/bookings)."""
    room_type = RoomType.query.get(room_type_id)
    if not room_type:
        return jsonify({"error": "Room type not found."}), 404

    reviews = (
        Review.query.join(Booking, Review.booking_id == Booking.booking_id)
        .join(RoomType, Booking.room_id == RoomType.room_type_id, isouter=False)
    )
    # Simpler explicit query via rooms relationship to avoid join ambiguity:
    from app.models import Room
    reviews = (
        db.session.query(Review)
        .join(Booking, Review.booking_id == Booking.booking_id)
        .join(Room, Booking.room_id == Room.room_id)
        .filter(Room.room_type_id == room_type_id)
        .all()
    )

    avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None

    return jsonify({
        "room_type_id": room_type_id,
        "average_rating": avg_rating,
        "review_count": len(reviews),
        "reviews": [r.to_dict() for r in reviews],
    }), 200


@reviews_bp.route("/", methods=["GET"])
def list_all_reviews():
    """Public: latest reviews, e.g. for a testimonials section on the homepage."""
    limit = request.args.get("limit", default=10, type=int)
    reviews = Review.query.order_by(Review.created_at.desc()).limit(limit).all()
    return jsonify({"reviews": [r.to_dict() for r in reviews]}), 200
