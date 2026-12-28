# Intelligent Analysis and Data Visualization
Репозиторий курса "Интеллектуальный анализ и визуализация данных"


[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](#)
[![uv](https://img.shields.io/badge/uv-DE5FE9?logo=python&logoColor=white)](#)

[![Taipy](https://img.shields.io/badge/Taipy-FF4B4B?logo=python&logoColor=white)](#)
[![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=white)](#)
[![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly&logoColor=white)](#)
[![Parquet](https://img.shields.io/badge/Parquet-50ABF1?logo=apache&logoColor=white)](#)

[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](#)
[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=github-actions&logoColor=white)](#)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)](#)
[![K3s](https://img.shields.io/badge/K3s-FFC61C?logo=k3s&logoColor=black)](#)
[![OpenStack](https://img.shields.io/badge/OpenStack-ED1944?logo=openstack&logoColor=white)](#)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](#)
[![Traefik](https://img.shields.io/badge/Traefik-24A1C1?logo=traefikproxy&logoColor=white)](#)
[![GHCR](https://img.shields.io/badge/GHCR-181717?logo=github&logoColor=white)](#)
[![pytest](https://img.shields.io/badge/pytest-0A9EDC?logo=pytest&logoColor=white)](#)
[![Ruff](https://img.shields.io/badge/Ruff-D7FF64?logo=ruff&logoColor=black)](#)

## About

Проект предназначен для анализа карточек SOC-инцидентов, оценки качества ML-инференса и интерпретации предсказаний модели. Для подготовки данных SOC реализован отдельный DataOps-конвейер: он проверяет исходный набор, выполняет очистку и публикует версию данных, которую использует SOC Dashboard. Исходный набор данных представляет из себя 170 Мб parquet файл неочищенных реальный данных на основе SOC центра.

В репозитории находятся три приложения:

- **SOC Incident Dashboard** — аналитика карточек инцидентов информационной безопасности.
- **ML Model Dashboard** — анализ результатов инференса и качества предсказаний модели.
- **SHAP Dashboard** — интерпретация предсказаний модели с помощью SHAP.

DataOps-конвейер реализует последовательность Extract → Schema Validation → Data Quality → Quality Gate → Publish. Он сохраняет версии исходных наборов, отчёты проверки и указатель на последнюю успешно опубликованную версию. Конвейер можно запускать локально или в Kubernetes.

### Результаты

- Три самостоятельных аналитических дашборда на Taipy и Plotly.
- Автоматизированная подготовка SOC-данных с контрактами схемы и качества.
- Проверка качества перед публикацией и сохранение предыдущей версии при ошибке обработки.
- Версионирование пакетов данных с использованием `batch_id` и SHA-256.
- Воспроизводимое Python-окружение и автоматические проверки кода и тестов.
- Контейнеризация приложений и конфигурация развёртывания в OpenStack/Kubernetes.

Подробное описание архитектуры, этапов конвейера и облачного развёртывания приведено в [REPORT-OPENSTACK.md](REPORT-OPENSTACK.md).

## Технологический Стек

- **Язык:** Python 3.12+
- **Управление зависимостями:** uv
- **Дашборды:** Taipy 4.1.1
- **Обработка данных:** Pandas, PyArrow
- **Визуализация:** Plotly, Seaborn
- **DataOps:** Python, JSON-контракты, SHA-256
- **Тестирование и качество кода:** pytest, Ruff
- **Контейнеризация:** Docker
- **Оркестрация:** Kubernetes (K3s), Job, CronJob, Service, Ingress
- **Облачная инфраструктура:** OpenStack, Cinder, Terraform
- **CI/CD:** GitHub Actions, GitHub Container Registry (GHCR)

## Установка и запуск

### Предварительные требования
- [Python 3.12+](https://www.python.org/downloads/)
- Пакетный менеджер [uv](https://github.com/astral-sh/uv)
- Git
- Набор данных об инцидентах

Для развёртывания в OpenStack дополнительно потребуются Docker, Terraform, `kubectl` и доступ к облачному проекту и кластеру Kubernetes. Последовательность развёртывания приведена в [REPORT-OPENSTACK.md](REPORT-OPENSTACK.md).

### 1. Клонирование репозитория

```bash
git clone https://github.com/yrmint/ia-and-dv.git
cd ia-and-dv
```

### 2. Установка зависимостей

```bash
uv sync --locked
```

### 3. Подготовка данных

Скачайте наборы данных из [хранилища проекта](https://disk.yandex.ru/d/waiZmiOzun8EZA/Datasets). Parquet-файлы для локального запуска поместите в каталог `data/` в корне репозитория.

| Файл | Использование |
|---|---|
| `iavd_incidents_raw_target.parquet` | Исходные данные DataOps-конвейера и SOC Dashboard |
| `iavd_incidents_raw3_target.parquet` | Данные для ML Dashboard |
| `MODEL_PREDICTIONS_target.parquet` | Результаты предсказаний для ML Dashboard |

Файлы данных не входят в Git-репозиторий. SHAP Dashboard использует `shap_cards.csv` и `cards_practice.csv`, расположенные в `shap-dashboard/data/`.

### 4. Локальный запуск

#### 4.1. DataOps конвеер

ML Dashboard и SHAP Dashboard используют собственные входные наборы данных. Они не формируются основным DataOps-конвейером, который подготавливает данные для SOC Dashboard.

Перед первым запуском SOC Dashboard необходимо подготовить данные с помощью DataOps-конвейера. Из корневого каталога репозитория выполните:

```bash
uv run python -m dataops.pipeline \
  --source data/iavd_incidents_raw_target.parquet \
  --verbose
```

По умолчанию результаты сохраняются в `dataops/storage/`: исходные версии — в `raw/`, отчёты проверки схемы — в `validation/`, обработанные наборы и указатель на текущую версию — в `processed/`. SOC Dashboard читает опубликованный набор по указателю `dataops/storage/processed/current.json`. Если проверки не пройдены, новая версия не публикуется.

#### 4.2 Анализ карточек SOC

```bash
uv run --directory soc-dashboard python -m app
```

После запуска дашборд доступен на [localhost:5001](http://localhost:5001/)

#### 4.3 Анализ инференса модели

```bash
uv run --directory ml-dashboard python -m app
```

После запуска дашборд доступен на [localhost:5002](http://localhost:5002/)

#### 4.4 Анализ SHAP

```bash
uv run --directory shap-dashboard python -m app
```

После запуска дашборд доступен на [localhost:5003](http://localhost:5003/)

## Тестирование

Запуск тестов:

```bash
uv run pytest -v
```

Проверка качества кода с помощью Ruff:

```bash
uv run ruff check .
uv run ruff format --check .
```

GitHub Actions запускает проверки Ruff и pytest. Для предусмотренных workflow ветвей после успешных проверок также выполняется сборка и публикация Docker-образа в GHCR.
