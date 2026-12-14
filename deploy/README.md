#### Сборка (из корня репозитория):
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


#### Работа с k8s (на примере **SOC**):
1. Собрать обновлённый образ
```
docker build `
  -f deploy/Dockerfile `
  --target app `
  -t ia-and-dv/dashboard:dev `
  .
```

2. Импортировать новый образ в кластер
```
k3d image import ia-and-dv/dashboard:dev -c iavd
```

3. Перезапустить нужный Deployment
```
kubectl rollout restart deployment/soc -n ia-and-dv
```

4. Дождаться запуска
```
kubectl rollout status deployment/soc -n ia-and-dv
```