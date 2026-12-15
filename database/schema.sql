CREATE TABLE persons (
    person_id TEXT PRIMARY KEY CHECK (person_id <> '')
);
CREATE TABLE student_registrations (
    student_number TEXT PRIMARY KEY CHECK (student_number <> ''),
    person_id TEXT NOT NULL REFERENCES persons(person_id),
    program_code TEXT NOT NULL
);
CREATE TABLE exams (
    exam_id TEXT PRIMARY KEY,
    course_code TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0)
);
CREATE TABLE enrollments (
    student_number TEXT REFERENCES student_registrations(student_number),
    exam_id TEXT REFERENCES exams(exam_id),
    PRIMARY KEY (student_number, exam_id)
);
