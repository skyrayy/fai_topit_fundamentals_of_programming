from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from math import isfinite
from typing import Generator


class CourseTrackerError(Exception):
    """Базовая ошибка приложения."""


class ValidationError(CourseTrackerError):
    """Ошибка проверки входных данных."""


class NotFoundError(CourseTrackerError):
    """Запрошенный объект не найден."""


class DuplicateError(CourseTrackerError):
    """Объект с таким идентификатором уже существует."""


class SubmissionStatus(str, Enum):
    """Возможные статусы попытки сдачи."""

    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


@dataclass
class Student:
    """Участник учебного курса."""

    student_id: str
    full_name: str
    group: str
    registered_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    active: bool = True

    def __post_init__(self) -> None:
        """Проверяет обязательные поля студента."""
        self.student_id = self.student_id.strip()
        self.full_name = self.full_name.strip()
        self.group = self.group.strip()
        if not self.student_id or any(char.isspace() for char in self.student_id):
            raise ValidationError("Идентификатор студента не должен быть пустым или содержать пробелы.")
        if not self.full_name:
            raise ValidationError("Имя студента не должно быть пустым.")
        if not self.group:
            raise ValidationError("Группа не должна быть пустой.")


@dataclass
class Laboratory:
    """Лабораторная работа курса."""

    laboratory_id: str
    title: str
    description: str
    max_score: float
    deadline: str
    tags: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        """Нормализует теги и проверяет параметры работы."""
        self.laboratory_id = self.laboratory_id.strip()
        self.title = self.title.strip()
        self.description = self.description.strip()
        if not self.laboratory_id or any(char.isspace() for char in self.laboratory_id):
            raise ValidationError("Идентификатор работы не должен быть пустым или содержать пробелы.")
        if not self.title:
            raise ValidationError("Название работы не должно быть пустым.")
        if not isfinite(self.max_score) or self.max_score <= 0:
            raise ValidationError("Максимальный результат должен быть положительным.")
        try:
            date.fromisoformat(self.deadline)
        except ValueError as error:
            raise ValidationError("Дата должна иметь формат ГГГГ-ММ-ДД.") from error
        self.tags = {tag.strip().lower() for tag in self.tags if tag.strip()}


@dataclass
class Submission:
    """Одна попытка сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    comment: str = ""
    status: SubmissionStatus = SubmissionStatus.SUBMITTED

    def validate(self, max_score: float) -> None:
        """Проверяет номер попытки и диапазон результата."""
        if self.attempt <= 0 or self.attempt % 1 != 0:
            raise ValidationError("Номер попытки должен быть целым и положительным.")
        if not 0 <= self.score <= max_score:
            raise ValidationError(f"Результат должен находиться в диапазоне от 0 до {max_score}.")


class Course:
    """Хранит студентов, лабораторные работы и историю попыток."""

    def __init__(self) -> None:
        self.students: dict[str, Student] = {}
        self.laboratories: dict[str, Laboratory] = {}
        self.submissions: list[Submission] = []

    def add_student(self, student: Student) -> None:
        """Добавляет студента с уникальным идентификатором."""
        if not isinstance(student,Student):
            raise TypeError("Можно добавить только объекты Student.")        
        if student.student_id in self.students:
            raise DuplicateError(f"Студент {student.student_id} уже существует.")
        self.students[student.student_id] = student

    def add_laboratory(self, laboratory: Laboratory) -> None:
        """Добавляет лабораторную работу."""
        if not isinstance(laboratory,Laboratory):
            raise TypeError("Можно добавить только объекты Laboratory.")
        if laboratory.laboratory_id in self.laboratories:
            raise DuplicateError(f"Работа {laboratory.laboratory_id} уже существует.")
        self.laboratories[laboratory.laboratory_id] = laboratory

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента или сообщает, что он не найден."""
        try:
            return self.students[student_id]
        except KeyError as error:
            raise NotFoundError(f"Студент {student_id} не найден.") from error

    def get_laboratory(self, laboratory_id: str) -> Laboratory:
        """Возвращает лабораторную работу или сообщает, что она не найдена."""
        try:
            return self.laboratories[laboratory_id]
        except KeyError as error:
            raise NotFoundError(f"Работа {laboratory_id} не найдена.") from error

    def search_students(self, query: str) -> list[Student]:
        """Ищет студентов по имени, группе или идентификатору без учета регистра."""
        query = query.lower()
        found = [
            student for student in self.students.values()
            if query in student.full_name.lower()
            or query in student.group.lower()
            or query in student.student_id.lower()
        ]
        return sorted(found, key=lambda item: item.student_id.lower())

    def sorted_students(self, by: str = "name") -> list[Student]:
        """Сортирует по имени, группе или идентификатору."""
        fields = {"name": "full_name", "group": "group", "id": "student_id"}
        if by not in fields:
            raise ValidationError("Использование: student list [name|group|id]")
        return sorted(self.students.values(), key=lambda s: getattr(s, fields[by]).casefold())

    def set_active(self, student_id: str, active: bool) -> Student:
        student = self.get_student(student_id)
        student.active = active
        return student

    def search_laboratories(self, query: str) -> list[Laboratory]:
        """Ищет работы по названию, описанию и тегам."""
        query = query.lower()
        found = [
            lab for lab in self.laboratories.values()
            if query in lab.title.lower()
            or query in lab.description.lower()
            or any(query in tag for tag in lab.tags)
        ]
        return sorted(found, key=lambda item: item.laboratory_id.casefold())

    def add_submission(self, student_id: str, laboratory_id: str,
                       score: float, comment: str = "") -> Submission:
        """Создает попытку; ее номер назначается автоматически."""
        self.get_student(student_id)
        laboratory = self.get_laboratory(laboratory_id)
        previous = [
            item.attempt for item in self.submissions
            if item.student_id == student_id and item.laboratory_id == laboratory_id
        ]
        submission = Submission(
            student_id, laboratory_id, max(previous, default=0) + 1,
            score=score, comment=comment,
        )
        submission.validate(laboratory.max_score)
        self.submissions.append(submission)
        return submission

    def set_submission_status(self, student_id: str, laboratory_id: str,
                              attempt: int, status: SubmissionStatus,
                              comment: str = "") -> Submission:
        """Изменяет статус выбранной попытки."""
        for item in self.submissions:
            if (item.student_id == student_id and item.laboratory_id == laboratory_id
                    and item.attempt == attempt):
                item.status = status
                if comment:
                    item.comment = comment
                return item
        raise NotFoundError("Указанная попытка не найдена.")

    def student_history(self, student_id: str) -> list[Submission]:
        """Возвращает попытки студента по времени и номеру."""
        self.get_student(student_id)
        history = [item for item in self.submissions if item.student_id == student_id]
        return sorted(history, key=lambda item: (item.laboratory_id, item.submitted_at, item.attempt))

    def best_score(self, student_id: str, laboratory_id: str) -> float | None:
        """Возвращает лучший результат студента по работе."""
        self.get_student(student_id)
        self.get_laboratory(laboratory_id)
        scores = [
            item.score for item in self.submissions
            if item.student_id == student_id and item.laboratory_id == laboratory_id
        ]
        return max(scores) if scores else None

    def student_report(self, student_id: str) -> dict[str, object]:
        """Формирует краткую индивидуальную статистику."""
        student = self.get_student(student_id)
        attempts = [item for item in self.submissions if item.student_id == student_id]
        scores = [item.score for item in attempts]
        completed = sum(
            1 for lab_id in self.laboratories
            if any(item.laboratory_id == lab_id and item.status == SubmissionStatus.ACCEPTED
                   for item in attempts)
        )
        missing = [
            lab.title for lab in self.laboratories.values()
            if not any(item.laboratory_id == lab.laboratory_id
                       and item.status == SubmissionStatus.ACCEPTED for item in attempts)
        ]
        return {
            "name": student.full_name,
            "attempts": len(attempts),
            "best": max(scores) if scores else None,
            "average": sum(scores) / len(scores) if scores else None,
            "completed": completed,
            "total": len(self.laboratories),
            "missing": missing,
        }

    def group_report(self) -> dict[str, dict[str, float | int]]:
        """Считает число студентов и средний результат каждой группы."""

        students_count: dict[str, int] = {}
        scores: dict[str, list[float]] = {}
        for student in self.students.values():
            group = student.group
            if group not in students_count:
                students_count[group] = 0
                scores[group] = []

            students_count[group] += 1
            report = self.student_report(student.student_id)
            if report["average"] is not None:
                scores[group].append(float(report["average"]))

        result: dict[str, dict[str, float | int]] = {}
        for group in students_count:
            average = 0.0
            if scores[group]:
                average = sum(scores[group]) / len(scores[group])

            result[group] = {
                "students": students_count[group],
                "average": average
            }

        return result

    def laboratory_report(self, laboratory_id: str) -> dict[str, object]:
        """Возвращает статистику по одной лабораторной работе."""
        lab = self.get_laboratory(laboratory_id)
        attempts = [item for item in self.submissions if item.laboratory_id == laboratory_id]
        scores = [item.score for item in attempts]
        ranges = {"0-49": 0, "50-69": 0, "70-89": 0, "90-100": 0}
        for score in scores:
            percent = score / lab.max_score * 100
            key = "0-49" if percent < 50 else "50-69" if percent < 70 else "70-89" if percent < 90 else "90-100"
            ranges[key] += 1
        return {
            "title": lab.title, "attempts": len(attempts),
            "best": max(scores) if scores else None,
            "average": sum(scores) / len(scores) if scores else None,
            "distribution": ranges,
        }

    def missing_report(self) -> list[tuple[str, str]]:
        """Перечисляет пары студент—работа без принятой попытки."""
        return list(self.iter_missing())

    def iter_missing(self) -> Generator[tuple[str, str], None, None]:
        for student in self.students.values():
            for lab in self.laboratories.values():
                accepted = any(
                    item.student_id == student.student_id
                    and item.laboratory_id == lab.laboratory_id
                    and item.status == SubmissionStatus.ACCEPTED
                    for item in self.submissions
                )
                if not accepted:
                    yield student.full_name, lab.title

    def top_students(self, limit: int = 5) -> list[tuple[str, float]]:
        """Возвращает рейтинг по сумме лучших результатов; сохраняет равные места."""
        rating: list[tuple[str, float]] = []
        for student in self.students.values():
            total = sum(
                self.best_score(student.student_id, lab_id) or 0.0
                for lab_id in self.laboratories
            )
            rating.append((student.full_name, total))
        rating.sort(key=lambda item: item[1], reverse=True)
        if limit <= 0 or len(rating) <= limit:
            return rating
        threshold = rating[limit - 1][1]
        return [item for item in rating if item[1] >= threshold]

    def iter_submissions(self) -> Generator[Submission, None, None]:
        """Поочередно возвращает попытки без создания дополнительного списка."""
        yield from self.submissions

    def to_dict(self) -> dict[str, object]:
        """Преобразует состояние курса в структуру, совместимую с JSON."""
        return {
            "students": [
                {"student_id": s.student_id, "full_name": s.full_name, "group": s.group,
                 "registered_at": s.registered_at, "active": s.active}
                for s in self.students.values()
            ],
            "laboratories": [
                {"laboratory_id": lab.laboratory_id, "title": lab.title,
                 "description": lab.description, "max_score": lab.max_score,
                 "deadline": lab.deadline, "tags": sorted(lab.tags)}
                for lab in self.laboratories.values()
            ],
            "submissions": [
                {"student_id": s.student_id, "laboratory_id": s.laboratory_id,
                 "attempt": s.attempt, "score": s.score, "submitted_at": s.submitted_at,
                 "comment": s.comment, "status": s.status.value}
                for s in self.submissions
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Course":
        """Восстанавливает курс из JSON-совместимой структуры."""
        keys = ("students", "laboratories", "submissions")
        if not isinstance(data, dict) or not all(isinstance(data.get(k), list) for k in keys):
            raise ValidationError("Ожидается объект со списками students, laboratories, submissions.")
        course = cls()
        for item in data.get("students", []):  # type: ignore[union-attr]
            student = Student(**item)  # type: ignore[arg-type]
            course.add_student(student)
        for item in data.get("laboratories", []):  # type: ignore[union-attr]
            values = dict(item)  # type: ignore[arg-type]
            values["tags"] = set(values.get("tags", []))
            course.add_laboratory(Laboratory(**values))
        for item in data.get("submissions", []):  # type: ignore[union-attr]
            values = dict(item)  # type: ignore[arg-type]
            values["status"] = SubmissionStatus(values.get("status", "submitted"))
            submission = Submission(**values)
            submission.validate(course.get_laboratory(submission.laboratory_id).max_score)
            course.get_student(submission.student_id)
            course.submissions.append(submission)
        return course

    def __iter__(self) -> Generator[Submission, None, None]:
        """Позволяет перебирать попытки курса."""
        yield from self.submissions


    def __len__(self) -> int:
        """Возвращает количество попыток в курсе."""
        return len(self.submissions)
