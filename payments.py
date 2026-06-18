from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Payment, Booking
from app.utils import roles_required

payments_bp = Blueprint("payments", __name__)


@payments_bp.route("/", methods=["POST"])
@login_required
def create_payment():
    """Record a payment against a booking. Guests can pay for their own
    bookings; admin/staff can record payments (e.g. cash) for any booking."""
    data = request.get_json(silent=True) or {}

    booking_id = data.get("booking_id")
    amount = data.get("amount")
    payment_method = data.get("payment_method")
    transaction_ref = data.get("transaction_ref")

    if not booking_id or amount is None or not payment_method:
        return jsonify({"error": "booking_id, amount, and payment_method are required."}), 400

    if payment_method not in ("cash", "mobile_money", "card", "bank_transfer"):
        return jsonify({"error": "Invalid payment_method."}), 400

    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if current_user.role not in ("admin", "staff") and booking.user_id != current_user.user_id:
        return jsonify({"error": "You do not have permission to pay for this booking."}), 403

    if booking.booking_status == "cancelled":
        return jsonify({"error": "Cannot record a payment for a cancelled booking."}), 409

    payment = Payment(
        booking_id=booking_id,
        amount=amount,
        payment_method=payment_method,
        transaction_ref=transaction_ref,
        payment_status="pending",
    )
    db.session.add(payment)
    db.session.commit()

    return jsonify({"message": "Payment recorded.", "payment": payment.to_dict()}), 201


@payments_bp.route("/<int:payment_id>/confirm", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def confirm_payment(payment_id):
    """Mark a payment as completed (e.g. after verifying mobile money/bank transfer,
    or simulating a payment gateway callback)."""
    payment = Payment.query.get(payment_id)
    if not payment:
        return jsonify({"error": "Payment not found."}), 404

    payment.payment_status = "completed"
    payment.paid_at = datetime.utcnow()

    # Auto-confirm the booking once payment is completed
    if payment.booking.booking_status == "pending":
        payment.booking.booking_status = "confirmed"

    db.session.commit()

    return jsonify({"message": "Payment confirmed.", "payment": payment.to_dict()}), 200


@payments_bp.route("/<int:payment_id>/fail", methods=["POST"])
@login_required
@roles_required("admin", "staff")
def fail_payment(payment_id):
    payment = Payment.query.get(payment_id)
    if not payment:
        return jsonify({"error": "Payment not found."}), 404

    payment.payment_status = "failed"
    db.session.commit()

    return jsonify({"message": "Payment marked as failed.", "payment": payment.to_dict()}), 200


@payments_bp.route("/<int:payment_id>/refund", methods=["POST"])
@login_required
@roles_required("admin")
def refund_payment(payment_id):
    payment = Payment.query.get(payment_id)
    if not payment:
        return jsonify({"error": "Payment not found."}), 404

    if payment.payment_status != "completed":
        return jsonify({"error": "Only completed payments can be refunded."}), 409

    payment.payment_status = "refunded"
    db.session.commit()

    return jsonify({"message": "Payment refunded.", "payment": payment.to_dict()}), 200


@payments_bp.route("/booking/<int:booking_id>", methods=["GET"])
@login_required
def get_payments_for_booking(booking_id):
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found."}), 404

    if current_user.role not in ("admin", "staff") and booking.user_id != current_user.user_id:
        return jsonify({"error": "You do not have permission to view these payments."}), 403

    payments = Payment.query.filter_by(booking_id=booking_id).all()
    return jsonify({"payments": [p.to_dict() for p in payments]}), 200


@payments_bp.route("/", methods=["GET"])
@login_required
@roles_required("admin", "staff")
def list_all_payments():
    status = request.args.get("status")
    query = Payment.query
    if status:
        query = query.filter_by(payment_status=status)
    payments = query.order_by(Payment.created_at.desc()).all()
    return jsonify({"payments": [p.to_dict() for p in payments]}), 200
