# Bootstrap Guide - Flux Operator

This guide explains how to bootstrap your Kubernetes clusters with Flux Operator using the FluxInstance resources in this repository.

## Prerequisites

1. **Kubernetes cluster(s)** - one or more clusters (dev, staging, production)
2. **kubectl** - configured with access to your target cluster
3. **GitHub Personal Access Token** (PAT) or GitHub App credentials for private repos
4. **Flux Operator** - installed on the cluster

## Architecture Overview

Each environment has its own FluxInstance configuration:

```
bootstrap/
├── dev/
│   ├── fluxinstance.yaml      # Dev cluster Flux configuration
│   ├── kustomization.yaml     # References apps + dev environment
│   └── namespace.yaml
├── staging/
│   ├── fluxinstance.yaml      # Staging cluster Flux configuration
│   ├── kustomization.yaml     # References apps + staging environment
│   └── namespace.yaml
└── production/
    ├── fluxinstance.yaml      # Production cluster Flux configuration
    ├── kustomization.yaml     # References apps + production environment
    └── namespace.yaml
```

Each FluxInstance will:
- Install Flux components (source-controller, kustomize-controller, helm-controller, notification-controller)
- Sync from this Git repository
- Apply the ResourceSets from `apps/`
- Apply environment-specific inputs from `environments/{dev|staging|production}/`

## Step 1: Install Flux Operator

Install the Flux Operator on your cluster using Helm:

```bash
# Add the Flux Operator Helm repository
helm repo add flux-operator https://controlplaneio-fluxcd.github.io/charts
helm repo update

# Install Flux Operator
helm upgrade -i flux-operator flux-operator/flux-operator \
  --namespace flux-operator-system \
  --create-namespace \
  --wait
```

Verify the installation:

```bash
kubectl get pods -n flux-operator-system
kubectl get crds | grep fluxcd.controlplane.io
```

## Step 2: Create Git Authentication Secret

For **public repositories**, you can skip this step or create a secret without credentials.

For **private repositories**, create a Kubernetes secret with your Git credentials:

### Option A: GitHub Personal Access Token (Classic Method)

```bash
# Switch to your target cluster context
kubectl config use-context <your-cluster-context>

# Create the flux-system namespace
kubectl create namespace flux-system

# Create secret with GitHub PAT
kubectl create secret generic flux-system \
  --namespace=flux-system \
  --from-literal=username=git \
  --from-literal=password=<YOUR_GITHUB_TOKEN>
```

### Option B: GitHub App (Recommended for Organizations)

Follow the [GitHub App bootstrap guide](https://fluxcd.io/blog/2025/04/flux-operator-github-app-bootstrap/) to create a GitHub App and secret.

```bash
kubectl create secret generic flux-system \
  --namespace=flux-system \
  --from-literal=app-id=<APP_ID> \
  --from-literal=installation-id=<INSTALLATION_ID> \
  --from-file=private-key=<PATH_TO_PRIVATE_KEY>
```

### Option C: Public Repository (No Authentication)

For public repositories, create an empty secret:

```bash
kubectl create namespace flux-system
kubectl create secret generic flux-system \
  --namespace=flux-system \
  --from-literal=username=git \
  --from-literal=password=""
```

## Step 3: Bootstrap the Environment

Choose the environment you want to bootstrap and apply the FluxInstance:

### For Dev Environment

```bash
# Make sure you're on the correct cluster context
kubectl config use-context dev-cluster

# Apply the dev bootstrap configuration
kubectl apply -k bootstrap/dev/

# Or apply directly
kubectl apply -f bootstrap/dev/namespace.yaml
kubectl apply -f bootstrap/dev/fluxinstance.yaml
```

### For Staging Environment

```bash
kubectl config use-context staging-cluster
kubectl apply -k bootstrap/staging/
```

### For Production Environment

```bash
kubectl config use-context production-cluster
kubectl apply -k bootstrap/production/
```

## Step 4: Verify Bootstrap

After applying the FluxInstance, monitor the deployment:

### Check FluxInstance Status

```bash
# Check FluxInstance
kubectl get fluxinstance -n flux-system

# Detailed status
kubectl describe fluxinstance flux -n flux-system
```

### Check Flux Components

```bash
# Wait for Flux controllers to be ready
kubectl wait --for=condition=ready pod \
  -l app.kubernetes.io/part-of=flux \
  -n flux-system \
  --timeout=5m

# Check all pods
kubectl get pods -n flux-system
```

Expected output:
```
NAME                                  READY   STATUS    RESTARTS   AGE
helm-controller-xxx                   1/1     Running   0          2m
kustomize-controller-xxx              1/1     Running   0          2m
notification-controller-xxx           1/1     Running   0          2m
source-controller-xxx                 1/1     Running   0          2m
```

### Check GitRepository Sync

```bash
# Check if Git repository is synced
kubectl get gitrepository -n flux-system

# Check Kustomization resources
kubectl get kustomization -n flux-system
```

### Check ResourceSets

```bash
# Check ResourceSets
kubectl get resourcesets -n flux-system

# Check ResourceSetInputProviders
kubectl get resourcesetinputproviders -n flux-system
```

### Check Application Deployments

```bash
# Check HelmReleases across all namespaces
kubectl get helmreleases -A

# Check specific applications
kubectl get helmrelease -n cert-manager cert-manager
kubectl get helmrelease -n external-dns external-dns
kubectl get helmrelease -n monitoring kube-prometheus-stack
```

## Step 5: Monitor Reconciliation

Watch Flux reconcile your applications:

```bash
# Watch all HelmReleases
watch kubectl get helmreleases -A

# Stream logs from Flux controllers
kubectl logs -n flux-system -l app.kubernetes.io/part-of=flux --tail=100 -f

# Check specific controller logs
kubectl logs -n flux-system deploy/helm-controller -f
kubectl logs -n flux-system deploy/source-controller -f
```

## Troubleshooting

### FluxInstance Not Ready

```bash
# Check FluxInstance events
kubectl describe fluxinstance flux -n flux-system

# Check operator logs
kubectl logs -n flux-operator-system -l app.kubernetes.io/name=flux-operator -f
```

### Git Repository Not Syncing

```bash
# Check GitRepository status
kubectl describe gitrepository -n flux-system

# Verify secret exists
kubectl get secret flux-system -n flux-system

# Check source-controller logs
kubectl logs -n flux-system deploy/source-controller -f
```

### HelmRelease Failures

```bash
# Check HelmRelease status
kubectl describe helmrelease <name> -n <namespace>

# Check helm-controller logs
kubectl logs -n flux-system deploy/helm-controller -f

# Check if HelmRepository is accessible
kubectl get helmrepositories -A
```

### ResourceSet Not Creating Resources

```bash
# Check ResourceSet status
kubectl describe resourceset <name> -n flux-system

# Verify ResourceSetInputProviders have correct labels
kubectl get resourcesetinputproviders -n flux-system --show-labels

# Check if inputs match the ResourceSet selector
kubectl get resourcesetinputproviders -n flux-system -l app=cert-manager
```

## Advanced Configuration

### Customizing FluxInstance

Edit the FluxInstance in `bootstrap/{env}/fluxinstance.yaml` to:

- Change Flux version: `spec.distribution.version`
- Add/remove components: `spec.components`
- Change sync interval: `metadata.annotations."fluxcd.controlplane.io/reconcileEvery"`
- Modify Git branch: `spec.sync.ref`
- Change sync path: `spec.sync.path`

### Multi-Cluster Setup

For managing multiple clusters from a single repository:

1. Each cluster gets its own FluxInstance
2. Each FluxInstance points to environment-specific paths
3. Use separate kubeconfig contexts for each cluster
4. Apply the appropriate bootstrap configuration to each cluster

```bash
# Dev cluster
kubectl --context=dev-cluster apply -k bootstrap/dev/

# Staging cluster
kubectl --context=staging-cluster apply -k bootstrap/staging/

# Production cluster
kubectl --context=production-cluster apply -k bootstrap/production/
```

### Updating the Repository

Once bootstrapped, Flux automatically syncs changes from Git:

1. Make changes to your repository
2. Commit and push to the main branch
3. Flux will detect changes and reconcile (default: every 1 hour)
4. Force immediate reconciliation:

```bash
kubectl annotate gitrepository flux -n flux-system \
  reconcile.fluxcd.io/requestedAt="$(date +%s)" --overwrite
```

## Security Considerations

1. **Secrets Management**: Use sealed-secrets or external-secrets-operator for sensitive data
2. **RBAC**: Review and restrict permissions in flux-system namespace
3. **Network Policies**: Enabled by default in FluxInstance
4. **Git Authentication**: Use GitHub Apps or deploy keys instead of personal tokens
5. **Image Verification**: Consider enabling image signature verification in FluxInstance

## Next Steps

- Configure alerting with notification-controller
- Set up image automation for automatic updates
- Implement progressive delivery with Flagger
- Add multi-tenancy with flux-multi-tenancy

## Resources

- [Flux Operator Documentation](https://fluxoperator.dev/)
- [GitHub App Bootstrap Guide](https://fluxcd.io/blog/2025/04/flux-operator-github-app-bootstrap/)
- [FluxInstance CRD Reference](https://fluxcd.control-plane.io/operator/fluxinstance/)
- [Flux CD Documentation](https://fluxcd.io/flux/)
