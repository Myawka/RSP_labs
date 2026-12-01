# Интеграционные тесты репозиториев (ЛР №6)

    pip install -r requirements.txt -r requirements-dev.txt
    docker compose up -d
    docker compose exec db psql -U app_user -d app_db -c "CREATE DATABASE app_test;"
    docker compose run --rm migrate -path=/migrations -database "postgres://app_user:change_me123@db:5432/app_test?sslmode=disable" up

    # PowerShell
    $env:TEST_DATABASE_URL = "postgresql://app_user:change_me123@localhost:5432/app_test"
    pytest -v
