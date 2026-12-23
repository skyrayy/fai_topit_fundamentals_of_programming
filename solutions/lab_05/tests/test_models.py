import pytest

from course_tracker.models import Laboratory, Student, ValidationError


def test_student():
    student = Student("s1", "Анна Смирнова", "P1")
    assert (student.student_id, student.full_name, student.group) == ("s1", "Анна Смирнова", "P1")
    assert student.active and student.registered_at


def test_invalid_student():
    for sid, name in [("", "Анна"), ("s 1", "Анна"), ("s1", " ")]:
        with pytest.raises(ValidationError):
            Student(sid, name, "P1")


def test_lab():
    lab = Laboratory("l1", "Типы", "", 100, "2026-10-15", {"Python", " python ", ""})
    assert lab.laboratory_id == "l1" and lab.max_score == 100
    assert lab.tags == {"python"}


def test_invalid_maximum():
    for value in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            Laboratory("l1", "Типы", "", value, "2026-10-15")
