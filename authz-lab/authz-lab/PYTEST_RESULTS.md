# Статус проверки

Выполнена статическая проверка Python-файлов:

```bash
python -m py_compile python/app.py tests/test_authz_matrix.py tests/conftest.py tests/helpers.py
```

Полный запуск `pytest` в текущей среде не подтверждён: для него требуется установленный Flask. Числовые результаты тестирования не приводятся без фактического запуска.

Для проверки в среде задания:

```bash
cd python
pip install -r requirements.txt
python app.py

# в другом терминале
cd tests
pip install -r requirements.txt
pytest -q
```
