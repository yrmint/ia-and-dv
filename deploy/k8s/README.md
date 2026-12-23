### Контроль запусков через Kubernetes
#### Основные команды:

Состояние CronJob:
```
kubectl get cronjob -n ia-and-dv
```

История Job:
```
kubectl get jobs -n ia-and-dv
```

Состояние Pod Pipeline:
```
kubectl get pods -n ia-and-dv -l app=dataops-pipeline
```

Подробная информация о запуске:
```
kubectl describe job <job-name> -n ia-and-dv
```

Логи запуска:
```
kubectl logs job/<job-name> -n ia-and-dv
```

События Kubernetes:
```
kubectl get events -n ia-and-dv --sort-by=.lastTimestamp
```

Для контроля регулярности запусков можно смотреть время последнего планового и успешного выполнения:
```
kubectl get cronjob dataops-pipeline -n ia-and-dv `
  -o jsonpath='{.status.lastScheduleTime}{"`n"}{.status.lastSuccessfulTime}{"`n"}'
```