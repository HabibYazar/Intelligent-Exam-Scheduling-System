CREATE TABLE rooms (
    room_id TEXT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
CREATE TABLE staff (
    staff_id TEXT PRIMARY KEY
);
CREATE TABLE exam_instructors (
    exam_id TEXT PRIMARY KEY REFERENCES exams(exam_id),
    staff_id TEXT NOT NULL REFERENCES staff(staff_id)
);
CREATE TABLE room_availability (
    room_id TEXT REFERENCES rooms(room_id),
    start_minute INTEGER CHECK (start_minute >= 0),
    end_minute INTEGER CHECK (end_minute > start_minute),
    PRIMARY KEY (room_id, start_minute, end_minute)
);
CREATE TABLE staff_availability (
    staff_id TEXT REFERENCES staff(staff_id),
    role TEXT CHECK (role IN ('instructor', 'proctor')),
    start_minute INTEGER CHECK (start_minute >= 0),
    end_minute INTEGER CHECK (end_minute > start_minute),
    PRIMARY KEY (staff_id, role, start_minute, end_minute)
);
