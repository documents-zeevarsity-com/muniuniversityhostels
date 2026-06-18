from datetime import datetime
from flask_login import UserMixin
from app import db, bcrypt


class User(db.Model, UserMixin):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False, unique=True)
    phone = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum("guest", "admin", "staff", name="user_role"),
                      nullable=False, default="guest")
    national_id_or_reg = db.Column(db.String(50))
    gender = db.Column(db.Enum("male", "female", "other", name="user_gender"))
    is_active_flag = db.Column("is_active", db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    bookings = db.relationship("Booking", backref="user", lazy=True)
    reviews = db.relationship("Review", backref="user", lazy=True)

    # Flask-Login requires get_id; primary key is user_id not id
    def get_id(self):
        return str(self.user_id)

    @property
    def is_active(self):
        return self.is_active_flag

    def set_password(self, raw_password):
        self.password_hash = bcrypt.generate_password_hash(raw_password).decode("utf-8")

    def check_password(self, raw_password):
        return bcrypt.check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "gender": self.gender,
            "national_id_or_reg": self.national_id_or_reg,
            "is_active": self.is_active_flag,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RoomType(db.Model):
    __tablename__ = "room_types"

    room_type_id = db.Column(db.Integer, primary_key=True)
    type_name = db.Column(db.String(80), nullable=False, unique=True)
    description = db.Column(db.Text)
    capacity = db.Column(db.Integer, nullable=False)
    price_per_night = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    rooms = db.relationship("Room", backref="room_type", lazy=True)
    images = db.relationship("RoomImage", backref="room_type", lazy=True)

    def to_dict(self):
        return {
            "room_type_id": self.room_type_id,
            "type_name": self.type_name,
            "description": self.description,
            "capacity": self.capacity,
            "price_per_night": float(self.price_per_night),
            "images": [img.image_url for img in self.images],
        }


class Room(db.Model):
    __tablename__ = "rooms"

    room_id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(20), nullable=False, unique=True)
    room_type_id = db.Column(db.Integer, db.ForeignKey("room_types.room_type_id"), nullable=False)
    floor_number = db.Column(db.Integer)
    block_name = db.Column(db.String(50))
    status = db.Column(
        db.Enum("available", "occupied", "maintenance", "reserved", name="room_status"),
        nullable=False, default="available"
    )
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="room", lazy=True)

    def to_dict(self):
        return {
            "room_id": self.room_id,
            "room_number": self.room_number,
            "room_type_id": self.room_type_id,
            "room_type_name": self.room_type.type_name if self.room_type else None,
            "price_per_night": float(self.room_type.price_per_night) if self.room_type else None,
            "floor_number": self.floor_number,
            "block_name": self.block_name,
            "status": self.status,
            "notes": self.notes,
        }


class Booking(db.Model):
    __tablename__ = "bookings"

    booking_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey("rooms.room_id"), nullable=False)
    check_in_date = db.Column(db.Date, nullable=False)
    check_out_date = db.Column(db.Date, nullable=False)
    num_guests = db.Column(db.Integer, nullable=False, default=1)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    booking_status = db.Column(
        db.Enum("pending", "confirmed", "checked_in", "checked_out", "cancelled",
                name="booking_status"),
        nullable=False, default="pending"
    )
    special_requests = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    payments = db.relationship("Payment", backref="booking", lazy=True, cascade="all, delete-orphan")
    review = db.relationship("Review", backref="booking", lazy=True, uselist=False)

    def to_dict(self):
        return {
            "booking_id": self.booking_id,
            "user_id": self.user_id,
            "guest_name": self.user.full_name if self.user else None,
            "room_id": self.room_id,
            "room_number": self.room.room_number if self.room else None,
            "check_in_date": self.check_in_date.isoformat(),
            "check_out_date": self.check_out_date.isoformat(),
            "num_guests": self.num_guests,
            "total_amount": float(self.total_amount),
            "booking_status": self.booking_status,
            "special_requests": self.special_requests,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Payment(db.Model):
    __tablename__ = "payments"

    payment_id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(
        db.Enum("cash", "mobile_money", "card", "bank_transfer", name="payment_method"),
        nullable=False
    )
    transaction_ref = db.Column(db.String(100))
    payment_status = db.Column(
        db.Enum("pending", "completed", "failed", "refunded", name="payment_status"),
        nullable=False, default="pending"
    )
    paid_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "payment_id": self.payment_id,
            "booking_id": self.booking_id,
            "amount": float(self.amount),
            "payment_method": self.payment_method,
            "transaction_ref": self.transaction_ref,
            "payment_status": self.payment_status,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RoomImage(db.Model):
    __tablename__ = "room_images"

    image_id = db.Column(db.Integer, primary_key=True)
    room_type_id = db.Column(db.Integer, db.ForeignKey("room_types.room_type_id"), nullable=False)
    image_url = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.String(150))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Review(db.Model):
    __tablename__ = "reviews"

    review_id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    rating = db.Column(db.SmallInteger, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "review_id": self.review_id,
            "booking_id": self.booking_id,
            "user_id": self.user_id,
            "guest_name": self.user.full_name if self.user else None,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"))
    action = db.Column(db.String(255), nullable=False)
    table_affected = db.Column(db.String(80))
    record_id = db.Column(db.Integer)
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
