# DataOps ↔ SOC Kubernetes storage integration

This patch makes the SOC Deployment and the DataOps Job use the same PVC at
`/app/data`, while keeping the SOC mount read-only.

## Files

- `soc-dashboard/config.py`: adds `SOC_PROCESSED_DIR`; local default remains
  `dataops/storage/processed` inside the repository.
- `deploy/k8s/soc.yaml`: points SOC at `/app/data/processed` and mounts the PVC
  read-only.
- `deploy/k8s/dataops-job.yaml`: one-shot Job that runs the complete pipeline
  and writes raw, validation and processed artifacts to the PVC.

## Apply and run

The source file must already exist on the PVC at
`/app/data/iavd_incidents_raw_target.parquet`.

```bash
kubectl apply -f deploy/k8s/soc.yaml
kubectl create -f deploy/k8s/dataops-job.yaml
kubectl get jobs -n ia-and-dv
kubectl logs -n ia-and-dv job/<generated-job-name>
```

`generateName` gives every `kubectl create` a new Job name, so the same
manifest can be used for subsequent batches. After the Job succeeds, restart
SOC to reload `DATA_PATH`, which is resolved when the application imports its
configuration:

```bash
kubectl rollout restart deployment/soc -n ia-and-dv
kubectl rollout status deployment/soc -n ia-and-dv
```

Expected PVC layout:

```text
/app/data/
├── iavd_incidents_raw_target.parquet
├── raw/<batch_id>/
├── validation/<batch_id>/
└── processed/
    ├── current.json
    └── <batch_id>/
        ├── cleaned.parquet
        └── data_quality_report.json
```

## Storage note

The supplied PVC uses `ReadWriteOnce` with `local-path`. This is suitable when
SOC and the Job are scheduled on the same node (typical single-node local-path
cluster). If the cluster can schedule them on different nodes, use a storage
backend supporting `ReadWriteMany`, or otherwise ensure both workloads use the
same node. The SOC mount remains read-only; the Job mount is read-write.
