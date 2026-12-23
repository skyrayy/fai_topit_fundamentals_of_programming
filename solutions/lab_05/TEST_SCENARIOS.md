# Тестовые сценарии CourseTracker

Запустите приложение командой `python -m course_tracker` в новой копии проекта без файла `data/course.json`. Выполните сценарии по порядку. Файлы CSV лежат в папке `examples`.

### 1. Две попытки

```text
student add s1 "Анна Смирнова" P1
lab add l1 "Типы" 100 2026-10-15 python,types
submit s1 l1 80
submit s1 l1 87.5
submission accept s1 l1 2
report student s1
```

Получили две попытки, лучший балл 87,5, средний 83,75. Выполнена одна работа из одной.

### 2. Ошибка и отмена

```text
snapshot create
student deactivate s1
submit s1 l1 101
undo
student show s1
history s1
```

Программа отклонила 101 балл. Команда undo отменила деактивацию. Студент активен, в истории две попытки.

### 3. Восстановление снимка

```text
submission reject s1 l1 2 "Ошибка"
report missing
snapshot restore
report missing
```

После отклонения в списке появилась работа «Типы». После восстановления список пуст.

### 4. Импорт с ошибками

```text
import students examples/students.csv
import submissions examples/submissions.csv
student list id
report lab l1
```

В каждом файле приняты две строки и отклонена одна. У Олега нет группы, у Марии первая оценка выше 100. В курсе три студента и четыре попытки.

### 5. Экспорт и выход

```text
export json exports/report.json
export csv exports/report.csv
save
exit
```

В JSON есть три студента, одна работа и четыре попытки. В CSV записаны заголовок и четыре строки с попытками.

### 6. Повторный запуск

Снова выполните `python -m course_tracker` в той же папке.

```text
history s1
top 1
report missing
exit
```

У Анны две попытки, вторая принята. Лидирует Мария с 90 баллами. У Ивана и Марии нет принятых работ.
