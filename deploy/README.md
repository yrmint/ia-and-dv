#### Сборка (из корня репозитория):
```commandline
docker compose up --build -d
```


#### Работа с k8s:
1. Создать кластер
```commandline
k3d cluster create iavd `    
   --servers 1 `                                                                                                                                                                  
   --port "8080:80@loadbalancer" `                                                                                                                                                
   --port "8443:443@loadbalancer" `
  .

```

2. Подключить kubectl к кластеру:
```commandline
k3d kubeconfig merge iavd --kubeconfig-switch-context

kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A
```

3. Собрать и импортировать Docker-образ

```commandline
docker build `
  -f deploy/Dockerfile `
  --target app `
  -t ia-and-dv/dashboard:dev `
  .
```

4. Загрузить локальный образ в ноды кластера:
```commandline
k3d image import ia-and-dv/dashboard:dev -c iavd
```

5. Создать неймспейс:
```commandline
kubectl apply -f deploy/k8s/namespace.yaml
```

6. Развернуть pvc:
```commandline
kubectl apply -f deploy/k8s/storage.yaml
kubectl get pvc -n ia-and-dv
```

7. Перенести данные:
    1. Создать под:
    ```commandline
    kubectl apply -f deploy/k8s/data-loader.yaml
    kubectl wait --for=condition=Ready pod/data-loader -n ia-and-dv --timeout=120s
    ```
    2. Скопировать данные из корня:
    ```commandline
    kubectl cp .\data ia-and-dv/data-loader:/app -n ia-and-dv
    ```

    3. Проверить:
    ```commandline
    kubectl exec -n ia-and-dv data-loader -- ls -lah /app/data
    ```
   По этому пути должны лежать .parquet файлы.

   4. Удалить временный под:
    ```commandline
    kubectl delete pod data-loader -n ia-and-dv
    ```

8. Выполнить DataOps Pipeline:

   1. Запустить DataOps Job:
   ```commandline
   kubectl create -f deploy/k8s/dataops-job.yaml
   ```
   2. Посмотреть список Jobs:
   ```commandline
   kubectl get jobs -n ia-and-dv
   ```
   3. Посмотреть логи Job:
   ```commandline
   kubectl logs -n ia-and-dv job/<имя-job>
   ```
   4. Дождаться завершения:
   ```commandline
   kubectl wait --for=condition=Complete job/<имя-job> -n ia-and-dv --timeout=120s
   ```

9. Применить конфиги:
```commandline
kubectl apply -f deploy/k8s/soc.yaml
kubectl apply -f deploy/k8s/ml.yaml
kubectl apply -f deploy/k8s/shap.yaml
kubectl apply -f deploy/k8s/ingress.yaml
```

10. Проверить статусы
```commandline
kubectl rollout status deployment/soc -n ia-and-dv
kubectl rollout status deployment/ml -n ia-and-dv
kubectl rollout status deployment/shap -n ia-and-dv
```

11. Посмотреть состояние ресурсов
```commandline
kubectl get pods -n ia-and-dv -o wide
kubectl get deployments -n ia-and-dv
kubectl get services -n ia-and-dv
kubectl get ingress -n ia-and-dv
kubectl get pvc -n ia-and-dv
```

12. Посмотреть логи:
```commandline
kubectl logs -n ia-and-dv deployment/soc -f
kubectl logs -n ia-and-dv deployment/ml -f
kubectl logs -n ia-and-dv deployment/shap -f
```

#### Полезные команды
Посмотреть все поды:
```commandline
kubectl get pods -n ia-and-dv
```

Перезапустить нужный Deployment
```commandline
kubectl rollout restart deployment/soc -n ia-and-dv
```

Дождаться запуска
```commandline
kubectl rollout status deployment/soc -n ia-and-dv
```

Удалить кластер:
```commandline
k3d cluster delete iavd
```