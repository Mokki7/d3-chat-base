# TK Chat Backend

Бэкенд TK Chat

---

## Требования

- Python `>=3.12,<3.14`
- Poetry `>=2`

---

## Установка Poetry

### Windows / PowerShell
```powershell
python -m pip install --user pipx
python -m pipx ensurepath
# Перезапусти терминал

pipx install poetry
poetry --version
poetry config virtualenvs.in-project true
```


### Клонирование репо
```bash
git clone <REPO_URL>
cd tk-chat-backend
git checkout dev
```

### Установи зависимости
```bash
poetry install
```

### Миграции БД
```bash
poetry run alembic upgrade head
```


### Создание админа
```bash
poetry run python seed_admin.py
```


### Запуск сервера
```bash
poetry run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```