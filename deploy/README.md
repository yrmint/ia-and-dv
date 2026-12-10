Сборка (из корня репозитория):
```commandline
docker compose up --build -d
```

Запуск (Вместо *...* подставить soc/ml/shap):
```commandline
docker run --name soc -d -p 5001:5001  ia-and-dv/dashboard:debug soc
```
```commandline
docker run --name ml -d -p 5002:5002  ia-and-dv/dashboard:debug ml
```
```commandline
docker run --name shap -d -p 5003:5003  ia-and-dv/dashboard:debug shap
```

Образы НЕ собирают данные внутрь (кроме shap, у которого CSV в git).