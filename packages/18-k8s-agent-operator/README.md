# Kubernetes Agent Operator Lab

How quickly does a tenant-scoped controller repair a deleted or altered agent workload? This Go controller reconciles an `AgentWorkload` custom resource into a Kubernetes Deployment. It verifies the namespace tenant label, limits replicas to 1–3 and pins the permitted workload image. The service account can mutate Deployments only in the lab namespace.

## Verified on Oracle ARM

The [kind smoke artifact](../../artifacts/k8s-operator-smoke.json) records a real kind v0.33.0 / Kubernetes v1.37.0 cluster. It observed 1.04 s drift repair, 1.34 s deleted Deployment recovery, cross-tenant rejection with workload removal, and CRD replica quota rejection. Twelve scale reconciles had 1.01 s p50 and 1.02 s p95. The stable Compose billing `/health` endpoint returned 200 before and after; the drill issued zero billing mutations.

## Replay in an isolated ARM checkout

```sh
sh packages/18-k8s-agent-operator/scripts/setup-tools.sh "$PWD/../tools"
PATH="$PWD/../tools:$PATH"
kind create cluster --name agentlab
docker build -t agent-operator:lab packages/18-k8s-agent-operator
kind load docker-image agent-operator:lab --name agentlab
kubectl apply -f packages/18-k8s-agent-operator/manifests/install.yaml
kubectl -n agentlab rollout status deployment/agent-operator --timeout=120s
python3 packages/18-k8s-agent-operator/smoke.py --kubectl "$(command -v kubectl)"
kind delete cluster --name agentlab
```

The manifest uses a BusyBox workload. Pull `busybox:1.36.1` before testing if the cluster lacks egress. The smoke expects the separate billing service at `127.0.0.1:8001`; change the health check for a standalone lab. Install in a disposable cluster because the CRD, namespace and cluster role are cluster-scoped objects.

## Scope

This is a private operator lab, not the production billing deployment. The check proves reconciliation and isolation rules, not zero duplicate credits under a Kubernetes failover. There is one controller replica, one namespace and one allowed image; admission policy, multi-replica leader election and real agent scheduling remain future work. The lab cluster is deleted after verification; the six Compose services remain the live deployment.
