# CourseTracker

Консольный журнал учебного курса. Хранит студентов, лабораторные работы и попытки сдачи, строит отчёты и рейтинг.

## Установка и запуск

Нужен Python 3.10 или новее из-за match/case. Проверено на Python 3.13. Запускайте команды из каталога, где лежит этот README.

```sh
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m course_tracker
```

В Windows PowerShell для активации используйте `.\.venv\Scripts\Activate.ps1`. Само приложение использует стандартную библиотеку. pytest нужен для тестов.

## Команды

Квадратные скобки обозначают необязательные аргументы, вертикальная черта разделяет варианты. Строки с пробелами заключайте в двойные кавычки.

```text
help
student add s001 "Анна Смирнова" P3120
student list [name|group|id]
student show s001
student deactivate s001
student activate s001
student search смир
lab add lab_01 "Базовые типы" 100 2026-10-15 python,types ["Описание"]
lab list
lab show lab_01
lab search python
submit s001 lab_01 87.5 "Первая попытка"
submission accept s001 lab_01 1
submission reject s001 lab_01 1 "Не пройдены проверки"
history s001
report student s001
report group
report lab lab_01
report missing
top 5
import students data/students.csv
import submissions data/submissions.csv
export json exports/report.json
export csv exports/report.csv
snapshot create
snapshot restore
undo
memory
memory profile
save
exit
```

Примеры accept и reject показывают два варианта смены статуса. Для зачёта нужна хотя бы одна принятая попытка. Лучший балл и среднее учитывают все попытки, включая отклонённые. Среднее группы считается по индивидуальным средним студентов с попытками. Рейтинг суммирует лучшие баллы за каждую работу и включает всех на границе отбора. Деактивация сохраняет историю и не запрещает новые попытки.

## Файлы

Пути отсчитываются от рабочего каталога. Кодировка UTF-8. При запуске читается data/course.json, при save и exit состояние записывается через временный файл. Журнал находится в data/course.log. При ошибке загрузки проверьте файл и восстановите его из копии. Экспорт JSON содержит то же состояние. Для пустого курса оно выглядит так

```json
{"students": [], "laboratories": [], "submissions": []}
```

- students содержит объекты с полями student_id, full_name, group, registered_at, active.
- laboratories содержит laboratory_id, title, description, max_score, deadline и массив tags.
- submissions содержит student_id, laboratory_id, attempt, score, submitted_at, comment, status. Статусы принимают значения submitted, accepted, rejected. Даты и время записаны в ISO 8601.

Пример students.csv

```csv
student_id,full_name,group
s001,Анна Смирнова,P3120
```

Пример submissions.csv для уже созданных студента и работы

```csv
student_id,laboratory_id,score,comment
s001,lab_01,87.5,Первая попытка
```

Разделитель — запятая, десятичный знак — точка. Комментарий необязателен. Экспорт CSV содержит все поля попыток в порядке, указанном выше. Повторный импорт создаёт новые попытки с новым временем, номером и статусом submitted. Для восстановления всего состояния используйте JSON.

## Устройство и ограничения

- course_tracker/__main__.py запускает main из commands.py.
- commands.py содержит консольный цикл, обработчики, журналирование, файловые операции, транзакции и профилирование.
- models.py определяет модели, исключения и класс Course с операциями над данными и статистикой.
- tests/test_models.py и tests/test_services.py проверяют модели и методы курса в памяти.

Снимок и история undo живут до выхода. Глубокое копирование при изменениях увеличивает расход памяти. Команда memory profile измеряет дополнительный пик при полном обходе отчёта о несданных работах двумя способами и сбрасывает счётчик пика tracemalloc перед каждым замером. Результат зависит от среды. Одновременная запись из нескольких процессов не поддерживается.
