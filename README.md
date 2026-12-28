# biggie

Biggie is a tool dedicated to:
- quickly get data from (external) APIs into either a Mongo or Postgres database
- have it exposed/searchable via a dedicated API
- investigate it from a Jupyter Lab server

It is made of:
- an orchestrator based on Celery (including Beat) and asyncio
- a Spark cluster, a master and its workers
- API endpoints based on FastAPI
- MongoDB and PostgreSQL databases, with RabbitMQ as the broker of Celery
- a Jupyter Lab image to play around with all this

It runs on Kubernetes: see the example in [`deploy/k8s`](deploy/k8s/README.md).

It is currently set up to fetch data from the [GitHub Events API](https://api.github.com/events)
then stream it into Mongo and have it exposed/analysed via several dedicated APIs.
It was fetching data from the Marvel API until version 0.4.0.

The repository itself is based on the ['Papel' repository](https://github.com/pierrz/papel).

---

### Table of Contents
- [Run](#run)
- [Test](#test)
- [Data acquisition](#data-acquisition)
- [Local URLs](#local-urls)
- [Development](#development)
- [Contribute](#contribute)

<br>

---


### Run

Follow [`deploy/k8s/README.md`](deploy/k8s/README.md). It needs a Kubernetes cluster and a GitHub token for the harvester.

<br>

### Test

The [CI pipeline](.github/workflows/ci.yml) builds the two images, starts MongoDB, PostgreSQL and a Spark cluster with
docker, and runs the tests in the images. It needs no repository secret: the database passwords are made up for each run,
and the tests call no live service. A pull request builds and tests, and pushes nothing. A push to `main` also publishes
both images to GHCR, tagged with the commit SHA.

A second [workflow](.github/workflows/k8s-example.yml) runs the Kubernetes example on a throwaway cluster.

<br>

### Data acquisition

The orchestrator:

  - downloads the events and saves them as files
  - reads these files and loads MongoDB through Spark
  - deletes the processed files once in a while

These tasks are **scheduled every minute** with a crontab setting, and a custom parameter schedules the cleaning step
separately while keeping it in step with the rest of the chain.

See `kwargs={"wait_minutes": 30}` in the `github_events_stream` schedule in [**`.../tasks/schedules.py`**](orchestrator/src/tasks/schedules.py#L25).

<br>

### Local URLs

After `kubectl -n biggie port-forward svc/api 8000:8000`:

[API docs](http://localhost:8000/docs)

- [List of PR events count per repo; default limit at 50 repos](http://localhost:8000/events/counts?limit=10)
- [PR events count for a given repo](http://localhost:8000/events/count?repo_name=<repository-name>)
- [Events total counts for all gathered repos with offset in minutes from now; default offset is 0 minute](http://localhost:8000/events/count_per_type/all?offset=<int>)
- [Events total counts for a given repo with offset; same default as above](http://localhost:8000/events/count_per_type?repo_name=<repository-name>&offset=<int>)
- [PR average delta for a given repository](http://localhost:8000/events/pr_average_delta?repo_name=<repository-name>)
- [Timeline of PR deltas for a given repository (dataviz); default size is 3](http://localhost:8000/events/pr_deltas_timeline?repo_name=<repository-name>&size=<int>)
- [Dashboard (list of counts for 50 most active repos)](http://localhost:8000/events/dashboard)
- [Detailed UI for a given repo, based on several endpoints and dataviz above.](http://localhost:8000/events/details?repo_name=<repository-name>)

NB: The repository name parameter takes the full repository name
including the actor name such as `pierrz/biggie`.

### Development

The dependencies are managed with [uv](https://docs.astral.sh/uv/), one project for the development tools at the root and one
each in `api` and `orchestrator`:

```
uv sync
uv run pre-commit install
```

<br>

### Contribute
You can always propose a PR based on a `TODO`, just don't forget to update the release version
in all `pyproject.toml` files.
