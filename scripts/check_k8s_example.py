#!/usr/bin/env python3
"""
Checks of the Kubernetes example in deploy/k8s (the 'render' job of .github/workflows/k8s-example.yml, or by hand):

    kubectl kustomize deploy/k8s > rendered.yaml
    python3 scripts/check_k8s_example.py rendered.yaml deploy/k8s

What a typo would break without anyone noticing before a cluster does. It checks that
  - every container and init container of a Deployment or StatefulSet has CPU and memory requests and limits,
  - no manifest names anything specific to a cluster, and no MongoDB address is a 'mongodb+srv' one (see FORBIDDEN),
  - no image uses ':latest' or has no tag, and no volume is a hostPath,
  - the Secret example holds placeholders only (every value contains CHANGE_ME),
  - the wiring is complete: Service selectors and named ports, ConfigMaps, Secret keys and claims that a pod refers to,
  - the PostgreSQL init script of the manifests is the one of db/postgres,
  - the Spark master and worker run the image that spark_cluster/Dockerfile builds on.

The rendered file is the output of 'kubectl kustomize'. Needs PyYAML.
"""

import sys
from pathlib import Path

import yaml

# the last one: the connector holds the Java driver at a version with a known flaw in SRV lookups
FORBIDDEN = ("tailscale", "ts.net", "traefik", "cert-manager", "mongodb+srv")
INIT_SCRIPT = Path("db/postgres/init-postgres.sh")
SPARK_DOCKERFILE = Path("spark_cluster/Dockerfile")
WORKLOADS = ("Deployment", "StatefulSet")
EXAMPLE_FILE = "secret.yaml.example"


def load(path):
    with open(path, encoding="utf-8") as handle:
        return [doc for doc in yaml.safe_load_all(handle) if doc]


def pod_spec(doc):
    return doc["spec"]["template"]["spec"]


def containers(doc):
    spec = pod_spec(doc)
    return spec.get("initContainers", []) + spec["containers"]


def check_resources(doc, where, errors):
    for container in containers(doc):
        resources = container.get("resources", {})
        for kind in ("requests", "limits"):
            for res in ("cpu", "memory"):
                if res not in resources.get(kind, {}):
                    errors.append(
                        f"{where}: {doc['kind']}/{doc['metadata']['name']}, container "
                        f"{container['name']}: no resources.{kind}.{res}"
                    )


def check_images_and_volumes(doc, where, errors):
    name = f"{where}: {doc['kind']}/{doc['metadata']['name']}"
    for container in containers(doc):
        image = container["image"]
        last = image.rsplit("/", 1)[-1]
        if "@sha256:" not in image and (":" not in last or last.endswith(":latest")):
            errors.append(f"{name}: image '{image}' needs an explicit tag (not latest)")
        if container.get("imagePullPolicy") != "IfNotPresent":
            errors.append(
                f"{name}: container {container['name']} needs imagePullPolicy: IfNotPresent"
            )
    for volume in pod_spec(doc).get("volumes", []):
        if "hostPath" in volume:
            errors.append(f"{name}: volume {volume['name']} is a hostPath")


def check_placeholders(docs, errors):
    """The one Secret of the example, which may hold placeholders only. Returns its name and the names of its keys."""
    examples = [d for d in docs if d["kind"] == "Secret"]
    if len(examples) != 1:
        errors.append(f"{EXAMPLE_FILE}: expected one Secret, found {len(examples)}")
        return {}
    entries = examples[0].get("stringData", {})
    if examples[0].get("data"):
        errors.append(f"{EXAMPLE_FILE}: use stringData with placeholders, not data")
    for key, value in entries.items():
        if "CHANGE_ME" not in str(value):
            errors.append(f"{EXAMPLE_FILE}: {key} is not a CHANGE_ME placeholder")
    return {"name": examples[0]["metadata"]["name"], "keys": set(entries)}


def of_kind(docs, *kinds):
    return [d for d in docs if d["kind"] in kinds]


def check_volumes(doc, name, config_maps, claims, errors):
    spec = pod_spec(doc)
    declared = {v["name"] for v in spec.get("volumes", [])}
    declared |= {
        t["metadata"]["name"] for t in doc["spec"].get("volumeClaimTemplates", [])
    }
    for volume in spec.get("volumes", []):
        if "configMap" in volume and volume["configMap"]["name"] not in config_maps:
            errors.append(
                f"{name}: ConfigMap {volume['configMap']['name']} does not exist"
            )
        claim = volume.get("persistentVolumeClaim", {}).get("claimName")
        if claim and claim not in claims:
            errors.append(f"{name}: claim {claim} does not exist")
    for container in containers(doc):
        for mount in container.get("volumeMounts", []):
            if mount["name"] not in declared:
                errors.append(
                    f"{name}: {container['name']} mounts the unknown volume {mount['name']}"
                )


def check_env(doc, name, config_maps, example, errors):
    for container in containers(doc):
        for source in container.get("envFrom", []):
            if (
                "configMapRef" in source
                and source["configMapRef"]["name"] not in config_maps
            ):
                errors.append(
                    f"{name}: ConfigMap {source['configMapRef']['name']} does not exist"
                )
            if "secretRef" in source:
                errors.append(
                    f"{name}: envFrom a Secret hands over every key, name the keys one by one"
                )
        for env in container.get("env", []):
            ref = env.get("valueFrom", {})
            cm_ref, key_ref = ref.get("configMapKeyRef"), ref.get("secretKeyRef")
            if cm_ref and cm_ref["key"] not in config_maps.get(cm_ref["name"], set()):
                errors.append(
                    f"{name}: {env['name']} reads {cm_ref['name']}/{cm_ref['key']}, which does not exist"
                )
            if key_ref and (
                key_ref["name"] != example.get("name")
                or key_ref["key"] not in example.get("keys", set())
            ):
                errors.append(
                    f"{name}: {env['name']} reads a key that {EXAMPLE_FILE} does not have"
                )


def check_workload(doc, config_maps, claims, example, errors):
    name = f"{doc['kind']}/{doc['metadata']['name']}"
    labels = doc["spec"]["template"]["metadata"].get("labels", {})
    if any(
        labels.get(k) != v for k, v in doc["spec"]["selector"]["matchLabels"].items()
    ):
        errors.append(f"{name}: the selector does not match the labels of its pods")
    check_volumes(doc, name, config_maps, claims, errors)
    check_env(doc, name, config_maps, example, errors)


def check_service(service, workloads, errors):
    name = f"Service/{service['metadata']['name']}"
    selector = service["spec"]["selector"]
    targets = [
        w
        for w in workloads
        if selector.items()
        <= w["spec"]["template"]["metadata"].get("labels", {}).items()
    ]
    if not targets:
        errors.append(
            f"{name}: no Deployment or StatefulSet carries its selector {selector}"
        )
        return
    port_names = {
        p["name"]
        for c in containers(targets[0])
        for p in c.get("ports", [])
        if "name" in p
    }
    for port in service["spec"]["ports"]:
        if isinstance(port["targetPort"], str) and port["targetPort"] not in port_names:
            errors.append(
                f"{name}: targetPort {port['targetPort']} is not a named port of the pods"
            )


def check_wiring(docs, example, errors):
    config_maps = {
        d["metadata"]["name"]: set(d.get("data", {}))
        for d in of_kind(docs, "ConfigMap")
    }
    claims = {d["metadata"]["name"] for d in of_kind(docs, "PersistentVolumeClaim")}
    workloads = of_kind(docs, *WORKLOADS)
    for doc in workloads:
        check_workload(doc, config_maps, claims, example, errors)
    services = of_kind(docs, "Service")
    for service in services:
        check_service(service, workloads, errors)


def check_init_script(docs, errors):
    scripts = [d["data"].get("init-postgres.sh") for d in of_kind(docs, "ConfigMap")]
    if INIT_SCRIPT.read_text(encoding="utf-8") not in scripts:
        errors.append(f"the init script of postgres.yaml differs from {INIT_SCRIPT}")


def check_spark_image(docs, errors):
    lines = SPARK_DOCKERFILE.read_text(encoding="utf-8").splitlines()
    base = [line.split()[1] for line in lines if line.startswith("FROM ")]
    spark = [
        d
        for d in of_kind(docs, "Deployment")
        if d["metadata"]["name"].startswith("spark-")
    ]
    for doc in spark:
        for container in containers(doc):
            if [container["image"]] != base:
                errors.append(
                    f"Deployment/{doc['metadata']['name']}: the image differs from the one in {SPARK_DOCKERFILE}"
                )


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    rendered, directory = argv[1], Path(argv[2])
    errors = []

    # the words that must not appear in any manifest of the directory (the README may explain what is left out)
    manifests = [
        p
        for p in sorted(directory.rglob("*"))
        if p.suffix in (".yaml", ".yml", ".example")
    ]
    for path in manifests:
        text = path.read_text(encoding="utf-8").lower()
        errors += [f"{path}: contains '{word}'" for word in FORBIDDEN if word in text]

    docs = load(rendered)
    example = check_placeholders(load(directory / EXAMPLE_FILE), errors)
    for doc in docs:
        if doc["kind"] in WORKLOADS:
            check_resources(doc, "render", errors)
            check_images_and_volumes(doc, "render", errors)
    check_wiring(docs, example, errors)
    check_init_script(docs, errors)
    check_spark_image(docs, errors)

    kinds = sorted({d["kind"] for d in docs})
    print(
        f"{len(docs)} objects in the render ({', '.join(kinds)}), {len(manifests)} manifest files read"
    )
    if errors:
        print("\n".join(f"ERROR {e}" for e in errors))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main(sys.argv)
