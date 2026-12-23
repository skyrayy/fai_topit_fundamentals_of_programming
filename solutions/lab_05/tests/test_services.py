import pytest

from course_tracker.models import (
    Course, DuplicateError, Laboratory, Student, SubmissionStatus, ValidationError,
)


def make_course():
    course = Course()
    course.add_student(Student("s1", "Анна", "P1"))
    course.add_laboratory(Laboratory("l1", "Типы", "", 100, "2026-10-15"))
    return course


def test_duplicate():
    course = make_course()
    with pytest.raises(DuplicateError):
        course.add_student(Student("s1", "Иван", "P2"))


def test_invalid_score():
    course = make_course()
    for score in (-1, 101):
        with pytest.raises(ValidationError):
            course.add_submission("s1", "l1", score)
    assert len(course) == 0


def test_attempts_and_best():
    course = make_course()
    first = course.add_submission("s1", "l1", 90)
    second = course.add_submission("s1", "l1", 60)
    assert (first.attempt, second.attempt) == (1, 2)
    assert course.best_score("s1", "l1") == 90


def test_average():
    course = make_course()
    course.add_submission("s1", "l1", 80)
    course.add_submission("s1", "l1", 87.5)
    assert course.student_report("s1")["average"] == pytest.approx(83.75)


def test_missing():
    course = make_course()
    course.add_submission("s1", "l1", 85)
    assert course.missing_report() == [("Анна", "Типы")]
    course.set_submission_status("s1", "l1", 1, SubmissionStatus.ACCEPTED)
    assert course.missing_report() == []


def test_equal_leaders():
    course = make_course()
    course.add_student(Student("s2", "Иван", "P2"))
    for sid in ("s1", "s2"):
        course.add_submission(sid, "l1", 90)
    assert course.top_students(1) == [("Анна", 90), ("Иван", 90)]


def test_independent_iterators():
    course = make_course()
    first = course.add_submission("s1", "l1", 80)
    second = course.add_submission("s1", "l1", 90)
    a, b = iter(course), iter(course)
    assert next(a) is first and next(a) is second
    assert next(b) is first
    assert list(course) == [first, second]


def test_score_boundaries():
    course = make_course()
    assert course.add_submission("s1", "l1", 0).score == 0
    assert course.add_submission("s1", "l1", 100).score == 100


def test_search_and_sort():
    course = make_course()
    course.add_student(Student("s2", "Алиса", "P0"))
    assert [s.student_id for s in course.search_students("АНН")] == ["s1"]
    assert [s.student_id for s in course.sorted_students("name")] == ["s2", "s1"]
    assert [s.student_id for s in course.sorted_students("id")] == ["s1", "s2"]
    assert [s.student_id for s in course.sorted_students("group")] == ["s2", "s1"]


def test_restore_course():
    course = make_course()
    course.add_submission("s1", "l1", 80)
    course.set_submission_status("s1", "l1", 1, SubmissionStatus.ACCEPTED)
    restored = Course.from_dict(course.to_dict())
    assert restored.to_dict() == course.to_dict()
    assert restored.add_submission("s1", "l1", 95).attempt == 2
    assert len(course) == 1
