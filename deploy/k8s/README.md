# biggie on Kubernetes: an example

A small, generic set of manifests for biggie's own pieces: the API, the orchestrator (Celery with its scheduler), a Spark
master and worker, MongoDB, PostgreSQL and RabbitMQ. Plain YAML with a `kustomization.yaml`: no Helm, no operator.

It is an example to start from, not a product: one replica of everything, no high availability, no backups. Read
[Before you expose anything](#before-you-expose-anything) and [Status](#status).

## Apply

You need a cluster with a default StorageClass, `kubectl`, and room for about 4 GiB of requests.

1. In `kustomization.yaml`, set the two `newTag` values to a commit of `main`: every push there publishes both images to GHCR,
   tagged with the commit. Take one that holds this folder.
2. Create the namespace, then the Secret:

   ```
   kubectl apply -f deploy/k8s/namespace.yaml
   cp deploy/k8s/secret.yaml.example deploy/k8s/secret.yaml
   # edit deploy/k8s/secret.yaml: replace every CHANGE_ME (the file is git-ignored)
   kubectl apply -f deploy/k8s/secret.yaml
   ```

   The Secret is applied by itself and is not in `kustomization.yaml`, so that a render never prints a real value.
3. Apply the rest and watch it start (a few minutes the first time, the images are large):

   ```
   kubectl apply -k deploy/k8s
   kubectl -n biggie get pods --watch
   ```

The passwords are used once, on empty volumes. Changing them in the Secret later does not change an existing database.

## Look at it

```
kubectl -n biggie port-forward svc/api 8000:8000
```

Then `http://localhost:8000/docs`, and `http://localhost:8000/events/dashboard` once the first events have arrived, a minute
or two after the start. The orchestrator's log tells what it does: `kubectl -n biggie logs deploy/orchestrator`.

The Spark master has a web page on port 8080, RabbitMQ one on port 15672: `kubectl port-forward` to their Services.

## What it does once it runs

Every minute the orchestrator downloads the public [GitHub events](https://api.github.com/events) with your token (about 16
requests), loads the issue, pull request and watch events into MongoDB through Spark, and cleans up later. The data grows
for as long as it runs: watch the MongoDB volume.

## Before you expose anything

- **The API and the Spark pages have no login** (master, worker, and the driver inside the orchestrator). MongoDB, PostgreSQL
  and RabbitMQ have one. Nothing is exposed outside the cluster. Put an authentication in front of anything you publish.
- **No NetworkPolicy is included**: any pod of the cluster can reach these Services, the Spark master among them, which runs
  what it is given. Add policies if your network plugin enforces them.
- **Do not use a `mongodb+srv://` address** (the usual form of a hosted MongoDB) with this version: the Spark connector holds
  the MongoDB Java driver at 5.1.x, which has a known flaw in SRV lookups
  ([CVE-2026-129932](https://github.com/mongodb/mongo-java-driver/security/advisories/GHSA-2wq4-4wj9-7pq3)).

## What is not here

The notebook, Flower, Mongo Express and DBeaver; an Ingress, certificates, DNS; backups, monitoring, autoscaling.

## Status

Checked by the `Kubernetes example` workflow (`.github/workflows/k8s-example.yml`) on the pull requests that touch this
folder, the Dockerfiles or the CI: the manifests render and pass `scripts/check_k8s_example.py`, and they are applied to a
throwaway single-node cluster on the CI runner, where one page of invented events goes through Spark into MongoDB and is
read back over the API. The scheduler is left out there, so the download from GitHub is not exercised.

It has never been applied to a real cluster. If something does not work on yours, an issue or a pull request is welcome.
