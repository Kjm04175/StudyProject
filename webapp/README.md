# 오늘의 빵

Django 실습 웹 앱. 상품 목록, 장바구니·주문, 픽업 예약 화면이 있다.

## 실행

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed --size large
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

## 테스트

```
.venv\Scripts\python.exe manage.py test
```
