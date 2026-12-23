"""Обработчики команд и интерактивный интерфейс CourseTracker."""
from __future__ import annotations

import copy
import csv
import json
import logging
import shlex
import sys
import tracemalloc
from pathlib import Path
from contextlib import contextmanager
from typing import Callable, Generator

from .models import (
    Course, CourseTrackerError, Laboratory,
    Student, SubmissionStatus, ValidationError
)

DATA_FILE = Path("data/course.json")
LOG_FILE = Path("data/course.log")


def logged(function: Callable[..., str]) -> Callable[..., str]:
    """Простой декоратор: записывает успешный вызов команды в журнал."""
    def wrapper(*args: object, **kwargs: object) -> str:
        result = function(*args, **kwargs)
        logging.info("%s: %s", function.__name__, result)
        return result
    return wrapper


class CommandProcessor:
    """Разбирает команды, вызывает методы курса и сохраняет состояние."""

    def __init__(self, data_file: Path = DATA_FILE) -> None:
        self.data_file = data_file
        self.course = Course()
        self.undo_stack: list[Course] = []
        self.snapshot: Course | None = None
        self.load()

    def load(self) -> None:
        """Загружает сохраненное состояние, если файл существует."""
        if self.data_file.exists():
            try:
                data = json.loads(self.data_file.read_text(encoding="utf-8"))
                self.course = Course.from_dict(data)
            except (OSError, ValueError, TypeError, AttributeError, OverflowError,
                    CourseTrackerError) as error:
                raise ValidationError(
                    f"Не удалось загрузить {self.data_file}: {error}. "
                    "Файл оставлен без изменений. Проверьте его перед запуском."
                ) from error

    @logged
    def save(self) -> str:
        """Атомарно сохраняет JSON через временный файл."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.data_file.with_suffix(self.data_file.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self.course.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.data_file)
        return "Данные сохранены."

    @contextmanager
    def transaction(self) -> Generator[None, None, None]:
        """Восстанавливает состояние курса при возникновении ошибки."""

        previous = copy.deepcopy(self.course)

        try:
            yield
        except Exception:
            self.course = previous
            raise
        else:
            self.undo_stack.append(previous)

    def execute(self, line: str) -> str:
        """Выполняет одну команду и возвращает текст результата."""
        try:
            parts = shlex.split(line)
            if not parts:
                return ""
            command = parts[0].lower()
            args = parts[1:]
            match command:
                case "help":
                    return self.help_text()
                case "exit":
                    self.save()
                    return "__EXIT__"
                case "save":
                    return self.save()
                case "student":
                    return self._student(args)
                case "lab":
                    return self._laboratory(args)
                case "submit":
                    return self._submit(args)
                case "submission":
                    return self._submission(args)
                case "history":
                    return self._history(args)
                case "report":
                    return self._report(args)
                case "top":
                    return self._top(args)
                case "import":
                    return self._import(args)
                case "export":
                    return self._export(args)
                case "snapshot":
                    return self._snapshot(args)
                case "undo":
                    return self._undo()
                case "memory":
                    return self._memory(args)
                case _:
                    return f"Неизвестная команда: {command}. Введите help."
        except (CourseTrackerError, ValueError, OSError) as error:
            logging.warning("Ошибка команды %s: %s", line, error)
            return f"Ошибка: {error}"

        except Exception as error:
            logging.exception("Внутренняя ошибка: %s", line)
            return f"Внутренняя ошибка: {error}"

    @logged
    def _student(self, args: list[str]) -> str:
        """Обрабатывает команды student."""
        if not args:
            raise ValidationError("Использование: student add|list|show|activate|deactivate|search ...")
        action = args[0]
        match action:
            case "add":
                if len(args) == 4:
                    with self.transaction():
                        self.course.add_student(
                            Student(args[1], args[2], args[3])
                        )
                    return f"Студент {args[1]} добавлен."
                else:
                    raise ValidationError("Неверные аргументы команды student.")

            case "list":
                if len(args) > 2:
                    raise ValidationError("Использование: student list [name|group|id]")
                students = self.course.sorted_students(args[1] if len(args) == 2 else "name")
                lines: list[str] = []
                for student in students:
                    status = "активен" if student.active else "неактивен"
                    lines.append(
                        f"{student.student_id}: {student.full_name} | "
                        f"{student.group} | {status}"
                    )
                return "\n".join(lines) or "Студентов пока нет."

            case "show":
                if len(args) == 2:
                    s = self.course.get_student(args[1])
                    return f"{s.student_id}: {s.full_name}; группа: {s.group}; активен: {s.active}; регистрация: {s.registered_at}"
                else:
                    raise ValidationError("Неверные аргументы команды student.")

            case "activate" | "deactivate":
                if len(args) != 2:
                    raise ValidationError(f"Использование: student {action} ID")
                with self.transaction():
                    student = self.course.set_active(args[1], action == "activate")
                status = "активен" if student.active else "неактивен"
                return f"Студент {student.student_id}: {status}."

            case "search":
                if len(args) >= 2:
                    found = self.course.search_students(" ".join(args[1:]))
                    return "\n".join(f"{s.student_id}: {s.full_name} ({s.group})" for s in found) or "Ничего не найдено."
                else:
                    raise ValidationError("Неверные аргументы команды student.")

            case _:
                raise ValidationError("Неверные аргументы команды student.")

    @logged
    def _laboratory(self, args: list[str]) -> str:
        """Обрабатывает команды lab."""
        if not args:
            raise ValidationError("Использование: lab add|list|show|search ...")
        action = args[0]
        match action:
            case "add":
                if len(args) in (6, 7):
                    tags = set(args[5].split(","))
                    description = ""
                    if len(args) == 7:
                        description = args[6]

                    with self.transaction():
                        lab = Laboratory(
                            args[1],
                            args[2],
                            description,
                            float(args[3]),
                            args[4],
                            tags
                        )
                        self.course.add_laboratory(lab)

                    return f"Лабораторная работа {lab.laboratory_id} добавлена."
                else:
                    raise ValidationError("Неверные аргументы команды lab.")

            case "list":
                labs = sorted(self.course.laboratories.values(), key=lambda lab: lab.title.casefold())
                return "\n".join(f"{lab.laboratory_id}: {lab.title} | максимум {lab.max_score:g} | до {lab.deadline}"
                                for lab in labs) or "Лабораторных работ пока нет."

            case "show":
                if len(args) == 2:
                    lab = self.course.get_laboratory(args[1])
                    return f"{lab.laboratory_id}: {lab.title}\nОписание: {lab.description}\nМаксимум: {lab.max_score:g}\nСрок: {lab.deadline}\nТеги: {', '.join(sorted(lab.tags))}"
                else:
                    raise ValidationError("Неверные аргументы команды lab.")

            case "search":
                if len(args) >= 2:
                    found = self.course.search_laboratories(" ".join(args[1:]))
                    return "\n".join(f"{lab.laboratory_id}: {lab.title}" for lab in found) or "Ничего не найдено."
                else:
                    raise ValidationError("Неверные аргументы команды lab.")

            case _:
                raise ValidationError("Неверные аргументы команды lab.")

    @logged
    def _submit(self, args: list[str]) -> str:
        """Регистрирует новую попытку."""
        if len(args) < 3:
            raise ValidationError(
                'Использование: submit STUDENT_ID LAB_ID SCORE ["комментарий"]'
            )

        with self.transaction():
            submission = self.course.add_submission(
                args[0],
                args[1],
                float(args[2]),
                " ".join(args[3:])
            )

        return f"Сохранена попытка № {submission.attempt}."

    @logged
    def _submission(self, args: list[str]) -> str:
        """Меняет статус попытки."""
        if len(args) < 4 or args[0] not in ("accept", "reject"):
            raise ValidationError(
                'Использование: submission accept|reject '
                'STUDENT_ID LAB_ID ATTEMPT ["комментарий"]'
            )

        if args[0] == "accept":
            status = SubmissionStatus.ACCEPTED
        else:
            status = SubmissionStatus.REJECTED

        with self.transaction():
            item = self.course.set_submission_status(
                args[1],
                args[2],
                int(args[3]),
                status,
                " ".join(args[4:])
            )

        return f"Попытка получила статус {item.status.value}."

    def _history(self, args: list[str]) -> str:
        """Выводит историю попыток студента."""
        if len(args) != 1:
            raise ValidationError("Использование: history STUDENT_ID")
        history = self.course.student_history(args[0])
        return "\n".join(
            f"{item.laboratory_id} №{item.attempt}: {item.score:g}, {item.status.value}, {item.submitted_at} — {item.comment}"
            for item in history
        ) or "Попыток пока нет."

    def _report(self, args: list[str]) -> str:
        """Формирует отчеты студента, группы, работы или несданных работ."""
        if not args:
            raise ValidationError("Использование: report student|group|lab|missing")
        arg = args[0]
        match arg:
            case "student":
                if len(args) == 2:
                    data = self.course.student_report(args[1])
                    best = "нет" if data["best"] is None else f'{float(data["best"]):.2f}'
                    average = "нет" if data["average"] is None else f'{float(data["average"]):.2f}'
                    missing = ", ".join(data["missing"]) if data["missing"] else "нет"
                    return (f'{data["name"]}\nПопыток: {data["attempts"]}\n'
                            f'Выполнено работ: {data["completed"]}/{data["total"]}\n'
                            f'Лучший результат: {best}\nСредний результат: {average}\nНе сданы: {missing}')
                else:
                    raise ValidationError("Неверные аргументы report.")

            case "group":
                data = self.course.group_report()
                return "\n".join(f"{group}: студентов {values['students']}, средний результат {values['average']:.2f}"
                             for group, values in sorted(data.items())) or "Групп пока нет."

            case "lab":
                if len(args) == 2:
                    data = self.course.laboratory_report(args[1])
                    return (f'{data["title"]}\nПопыток: {data["attempts"]}\nЛучший: {data["best"]}\n'
                            f'Средний: {data["average"]}\nРаспределение: {data["distribution"]}')
                else:
                    raise ValidationError("Неверные аргументы report.")
            case "missing":
                return "\n".join(f"{student} — {lab}" for student, lab in self.course.missing_report()) or "Несданных работ нет."

            case _:
                raise ValidationError("Неверные аргументы report.")

    def _top(self, args: list[str]) -> str:
        """Показывает рейтинг студентов."""
        limit = int(args[0]) if args else 5
        rating = self.course.top_students(limit)
        return "\n".join(f"{index}. {name}: {score:g}" for index, (name, score) in enumerate(rating, 1)) or "Рейтинг пуст."

    @logged
    def _import(self, args: list[str]) -> str:
        """Импортирует CSV с обработкой ошибок отдельных строк."""
        if len(args) != 2 or args[0] not in ("students", "submissions"):
            raise ValidationError("Использование: import students|submissions FILE.csv")

        accepted = 0
        rejected = 0
        errors: list[str] = []
        with self.transaction():
            with open(args[1], newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                required = (("student_id", "full_name", "group") if args[0] == "students"
                            else ("student_id", "laboratory_id", "score"))
                for number, row in enumerate(reader, 2):
                    try:
                        if None in row:
                            raise ValidationError("Лишние поля в строке.")
                        for key in required:
                            if not (row.get(key) or "").strip():
                                raise ValidationError(f"Отсутствует значение {key}.")
                        if args[0] == "students":
                            student = Student(
                                row["student_id"],
                                row["full_name"],
                                row["group"]
                            )

                            self.course.add_student(student)

                        else:
                            self.course.add_submission(
                                row["student_id"],
                                row["laboratory_id"],
                                float(row["score"]),
                                row.get("comment") or ""
                            )

                        accepted += 1

                    except (KeyError, ValueError,
                            TypeError, CourseTrackerError) as error:
                        rejected += 1
                        errors.append(f"Строка {number}: {error}")

            if accepted == 0:
                raise ValidationError(
                    f"Принято: 0; отклонено: {rejected}.\n"
                    + "\n".join(errors)
                )

        result = f"Принято: {accepted}; отклонено: {rejected}."
        if errors:
            result += "\n" + "\n".join(errors)

        return result

    @logged
    def _export(self, args: list[str]) -> str:
        """Экспортирует текущее состояние в JSON или CSV."""
        if len(args) != 2 or args[0] not in ("json", "csv"):
            raise ValidationError("Использование: export json|csv FILE")
        path = Path(args[1])
        path.parent.mkdir(parents=True, exist_ok=True)
        if args[0] == "json":
            path.write_text(json.dumps(self.course.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["student_id", "laboratory_id", "attempt", "score", "submitted_at", "comment", "status"])
                for item in self.course.iter_submissions():
                    writer.writerow([item.student_id, item.laboratory_id, item.attempt, item.score,
                                     item.submitted_at, item.comment, item.status.value])
        return f"Экспорт завершен: {path}."

    @logged
    def _snapshot(self, args: list[str]) -> str:
        """Создает или восстанавливает снимок состояния."""
        if args == ["create"]:
            self.snapshot = copy.deepcopy(self.course)
            return "Снимок создан."

        if args == ["restore"]:
            if self.snapshot is None:
                raise ValidationError(
                    "Сначала создайте снимок: snapshot create"
                )

            with self.transaction():
                self.course = copy.deepcopy(self.snapshot)

            return "Состояние восстановлено."

        raise ValidationError(
            "Использование: snapshot create|restore"
        )

    @logged
    def _undo(self) -> str:
        """Отменяет последнее успешное изменение."""
        if not self.undo_stack:
            return "Нет изменений для отмены."
        self.course = self.undo_stack.pop()
        return "Последнее изменение отменено."

    def _memory(self, args: list[str]) -> str:
        """Показывает информацию об использовании памяти."""

        if args not in ([], ["profile"]):
            raise ValidationError("Использование: memory | memory profile")

        current, peak = tracemalloc.get_traced_memory()

        result = (
            f"Студенты: {len(self.course.students)}\n"
            f"Работы: {len(self.course.laboratories)}\n"
            f"Попытки: {len(self.course.submissions)}\n"
            f"Размер словаря студентов: "
            f"{sys.getsizeof(self.course.students)} байт\n"
            f"Размер словаря работ: "
            f"{sys.getsizeof(self.course.laboratories)} байт\n"
            f"Размер списка попыток: "
            f"{sys.getsizeof(self.course.submissions)} байт\n"
            f"Текущая память: {current} байт\n"
            f"Пиковая память: {peak} байт"
        )

        if args == ["profile"]:
            def measure(factory):
                tracemalloc.reset_peak()
                baseline = tracemalloc.get_traced_memory()[0]
                count = sum(1 for _ in factory())
                peak = tracemalloc.get_traced_memory()[1]
                return count, peak - baseline

            count, list_peak = measure(self.course.missing_report)
            _, generator_peak = measure(self.course.iter_missing)
            result += (
                f"\nСтрок в report missing: {count}"
                f"\nДополнительный пик (список): {list_peak} байт"
                f"\nДополнительный пик (генератор): {generator_peak} байт"
            )

        return result

    @staticmethod
    def help_text() -> str:
        """Возвращает справку по основным командам."""
        return """Команды CourseTracker:
    help | exit | save
    student add ID "Имя" GROUP
    student list [name|group|id] | show ID | activate ID | deactivate ID | search ТЕКСТ
    lab add ID "Название" MAX YYYY-MM-DD tag1,tag2 ["Описание"]
    lab list | show ID | search ТЕКСТ
    submit STUDENT_ID LAB_ID SCORE "Комментарий"
    submission accept|reject STUDENT_ID LAB_ID ATTEMPT "Комментарий"
    history STUDENT_ID
    report student ID | report group | report lab ID | report missing
    top [N]
    import students|submissions FILE.csv
    export json|csv FILE
    snapshot create|restore | undo
    memory | memory profile

    Пример:
    student add s001 "Анна Смирнова" P3120
    lab add lab_01 "Базовые типы" 100 2026-10-15 python,types
    submit s001 lab_01 87.5 "Первая попытка"
    submission accept s001 lab_01 1"""

    def run(self) -> None:
        """Запускает интерактивный цикл до команды exit или EOF."""
        print("CourseTracker 1.0")
        print("Введите help для просмотра команд.")
        while True:
            try:
                line = input("course-tracker> ")
            except (EOFError, KeyboardInterrupt):
                print("\n" + self.save())
                break
            result = self.execute(line)
            if result == "__EXIT__":
                print("Работа завершена.")
                break
            if result:
                print(result)


def main() -> None:
    """Настраивает журнал и запускает приложение."""

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    tracemalloc.start()
    try:
        CommandProcessor().run()
    except (CourseTrackerError, OSError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
