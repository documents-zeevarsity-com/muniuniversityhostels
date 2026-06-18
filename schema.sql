-- =====================================================================
-- HOSTEL / ACCOMMODATION BOOKING SYSTEM — MySQL SCHEMA
-- =====================================================================
-- Engine: MySQL 8.0+
-- Charset: utf8mb4
-- =====================================================================

CREATE DATABASE IF NOT EXISTS hostel_booking
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE hostel_booking;

SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------------
-- 1. USERS  (covers guests/students AND hostel admins/staff in one table,
--            differentiated by role)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS users;
CREATE TABLE users (
    user_id          INT AUTO_INCREMENT PRIMARY KEY,
    full_name        VARCHAR(150)        NOT NULL,
    email            VARCHAR(150)        NOT NULL UNIQUE,
    phone            VARCHAR(20)         NULL,
    password_hash    VARCHAR(255)        NOT NULL,
    role             ENUM('guest','admin','staff') NOT NULL DEFAULT 'guest',
    national_id_or_reg VARCHAR(50)       NULL,           -- e.g. student reg no. / national ID
    gender           ENUM('male','female','other') NULL,
    is_active        TINYINT(1)          NOT NULL DEFAULT 1,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP
                                            ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. ROOM TYPES  (e.g. Single, Double, Dormitory)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS room_types;
CREATE TABLE room_types (
    room_type_id     INT AUTO_INCREMENT PRIMARY KEY,
    type_name        VARCHAR(80)         NOT NULL UNIQUE,   -- 'Single', 'Double', 'Dormitory (4-bed)'
    description      TEXT                NULL,
    capacity         INT                 NOT NULL,          -- number of beds it sleeps
    price_per_night  DECIMAL(10,2)       NOT NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. ROOMS  (physical rooms, each tied to a room type)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS rooms;
CREATE TABLE rooms (
    room_id          INT AUTO_INCREMENT PRIMARY KEY,
    room_number      VARCHAR(20)         NOT NULL UNIQUE,
    room_type_id     INT                 NOT NULL,
    floor_number     INT                 NULL,
    block_name       VARCHAR(50)         NULL,              -- e.g. "Block A"
    status           ENUM('available','occupied','maintenance','reserved')
                                          NOT NULL DEFAULT 'available',
    notes            TEXT                NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rooms_room_type
        FOREIGN KEY (room_type_id) REFERENCES room_types(room_type_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. BOOKINGS
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS bookings;
CREATE TABLE bookings (
    booking_id       INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT                 NOT NULL,
    room_id          INT                 NOT NULL,
    check_in_date    DATE                NOT NULL,
    check_out_date   DATE                NOT NULL,
    num_guests       INT                 NOT NULL DEFAULT 1,
    total_amount     DECIMAL(10,2)       NOT NULL,
    booking_status   ENUM('pending','confirmed','checked_in','checked_out','cancelled')
                                          NOT NULL DEFAULT 'pending',
    special_requests TEXT                NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP
                                            ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_bookings_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_bookings_room
        FOREIGN KEY (room_id) REFERENCES rooms(room_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_dates CHECK (check_out_date > check_in_date)
) ENGINE=InnoDB;

CREATE INDEX idx_bookings_dates ON bookings(check_in_date, check_out_date);
CREATE INDEX idx_bookings_room ON bookings(room_id);
CREATE INDEX idx_bookings_user ON bookings(user_id);

-- ---------------------------------------------------------------------
-- 5. PAYMENTS
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS payments;
CREATE TABLE payments (
    payment_id       INT AUTO_INCREMENT PRIMARY KEY,
    booking_id       INT                 NOT NULL,
    amount           DECIMAL(10,2)       NOT NULL,
    payment_method   ENUM('cash','mobile_money','card','bank_transfer')
                                          NOT NULL,
    transaction_ref  VARCHAR(100)        NULL,
    payment_status   ENUM('pending','completed','failed','refunded')
                                          NOT NULL DEFAULT 'pending',
    paid_at          DATETIME            NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_payments_booking
        FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE INDEX idx_payments_booking ON payments(booking_id);

-- ---------------------------------------------------------------------
-- 6. ROOM IMAGES (optional gallery per room type, for frontend display)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS room_images;
CREATE TABLE room_images (
    image_id         INT AUTO_INCREMENT PRIMARY KEY,
    room_type_id     INT                 NOT NULL,
    image_url        VARCHAR(255)        NOT NULL,
    caption          VARCHAR(150)        NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_images_room_type
        FOREIGN KEY (room_type_id) REFERENCES room_types(room_type_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 7. REVIEWS  (guest feedback after stay)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS reviews;
CREATE TABLE reviews (
    review_id        INT AUTO_INCREMENT PRIMARY KEY,
    booking_id        INT                NOT NULL,
    user_id           INT                NOT NULL,
    rating            TINYINT            NOT NULL,         -- 1-5
    comment           TEXT               NULL,
    created_at        DATETIME           NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reviews_booking
        FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_reviews_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 8. AUDIT LOG  (tracks admin actions for accountability)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS audit_logs;
CREATE TABLE audit_logs (
    log_id           INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT                 NULL,
    action           VARCHAR(255)        NOT NULL,
    table_affected   VARCHAR(80)         NULL,
    record_id        INT                 NULL,
    details          TEXT                NULL,
    created_at       DATETIME            NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

SET FOREIGN_KEY_CHECKS = 1;

-- =====================================================================
-- SEED DATA
-- =====================================================================

-- Default admin account (password: Admin@123 — CHANGE AFTER FIRST LOGIN)
-- Hash below corresponds to 'Admin@123' using Werkzeug's pbkdf2:sha256 — regenerate via the app's seed script in practice.
INSERT INTO users (full_name, email, phone, password_hash, role, is_active)
VALUES ('System Administrator', 'admin@hostel.com', '0700000000',
        'PLACEHOLDER_WILL_BE_SET_BY_SEED_SCRIPT', 'admin', 1);

INSERT INTO room_types (type_name, description, capacity, price_per_night) VALUES
('Single Room', 'A private single-occupancy room with a study desk.', 1, 25000.00),
('Double Room', 'Shared room with two beds, ideal for friends or couples.', 2, 18000.00),
('Dormitory (4-bed)', 'Budget-friendly shared dormitory with 4 beds.', 4, 12000.00),
('Dormitory (8-bed)', 'Large shared dormitory with 8 beds.', 8, 9000.00);

INSERT INTO rooms (room_number, room_type_id, floor_number, block_name, status) VALUES
('A101', 1, 1, 'Block A', 'available'),
('A102', 1, 1, 'Block A', 'available'),
('A201', 2, 2, 'Block A', 'available'),
('A202', 2, 2, 'Block A', 'available'),
('B101', 3, 1, 'Block B', 'available'),
('B102', 3, 1, 'Block B', 'available'),
('B201', 4, 2, 'Block B', 'available');
