# Testing and Validation Guide

This document describes how to test and validate the GitOps repository before deploying to production.

## Quick Validation

Run the automated validation script to check all configurations:

```bash
python3 scripts/validate.py
```

This script validates:
- ✅ YAML syntax of all manifests
- ✅ Kustomization builds for all environments
- ✅ ResourceSet label selectors match ResourceSetInputProviders
- ✅ All template variables are defined in input providers

## Manual Validation Steps

### 1. YAML Syntax Validation

Validate YAML syntax using Python:

```bash
python3 -c "
import yaml
import sys
from pathlib import Path

files = list(Path('apps').rglob('*.yaml'))
files += list(Path('bootstrap').rglob('*.yaml'))
files += list(Path('environments').rglob('*.yaml'))

for f in files:
    try:
        with open(f) as file:
            yaml.safe_load_all(file)
        print(f'✓ {f}')
    except Exception as e:
        print(f'✗ {f}: {e}')
        sys.exit(1)
"
```

### 2. Kustomization Build Validation

Test that all kustomizations build successfully:

```bash
# Install kubectl if not available
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl

# Validate each environment
./kubectl kustomize bootstrap/dev/ > /dev/null && echo "✓ Dev bootstrap valid"
./kubectl kustomize bootstrap/staging/ > /dev/null && echo "✓ Staging bootstrap valid"
./kubectl kustomize bootstrap/production/ > /dev/null && echo "✓ Production bootstrap valid"

# Validate apps and environments
./kubectl kustomize apps/ > /dev/null && echo "✓ Apps valid"
./kubectl kustomize environments/dev/ > /dev/null && echo "✓ Dev environment valid"
./kubectl kustomize environments/staging/ > /dev/null && echo "✓ Staging environment valid"
./kubectl kustomize environments/production/ > /dev/null && echo "✓ Production environment valid"
```

### 3. Preview Generated Resources

See what will be deployed for each environment:

```bash
# Preview dev environment
./kubectl kustomize bootstrap/dev/

# Preview staging environment
./kubectl kustomize bootstrap/staging/

# Preview production environment
./kubectl kustomize bootstrap/production/
```

### 4. Count Resources

Check how many resources will be created:

```bash
echo "Dev: $(./kubectl kustomize bootstrap/dev/ | grep -c '^kind:')"
echo "Staging: $(./kubectl kustomize bootstrap/staging/ | grep -c '^kind:')"
echo "Production: $(./kubectl kustomize bootstrap/production/ | grep -c '^kind:')"
```

## Testing with a Local Cluster

### Prerequisites

You'll need one of these tools to create a local Kubernetes cluster:
- [kind](https://kind.sigs.k8s.io/) (Kubernetes in Docker)
- [k3d](https://k3d.io/) (k3s in Docker)
- [minikube](https://minikube.sigs.k8s.io/)

### Using kind

```bash
# Install kind
curl -Lo ./kind https://kind.sigs.k8s.io/dl/latest/kind-linux-amd64
chmod +x ./kind

# Create a test cluster
./kind create cluster --name flux-test

# Install Flux Operator
helm repo add flux-operator https://controlplaneio-fluxcd.github.io/charts
helm repo update
helm upgrade -i flux-operator flux-operator/flux-operator \
  --namespace flux-operator-system \
  --create-namespace \
  --wait

# Create Git secret (for public repos, password can be empty)
kubectl create namespace flux-system
kubectl create secret generic flux-system \
  --namespace=flux-system \
  --from-literal=username=git \
  --from-literal=password=""

# Apply bootstrap for dev
kubectl apply -k bootstrap/dev/

# Wait for Flux to be ready
kubectl wait --for=condition=ready pod \
  -l app.kubernetes.io/part-of=flux \
  -n flux-system \
  --timeout=5m

# Check FluxInstance status
kubectl get fluxinstance -n flux-system
kubectl describe fluxinstance flux -n flux-system

# Check ResourceSets
kubectl get resourcesets -n flux-system

# Check ResourceSetInputProviders
kubectl get resourcesetinputproviders -n flux-system

# Cleanup
./kind delete cluster --name flux-test
```

### Using k3d

```bash
# Install k3d
curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash

# Create cluster
k3d cluster create flux-test

# Follow the same steps as kind above for installation

# Cleanup
k3d cluster delete flux-test
```

## Validation Checklist

Before deploying to production, verify:

- [ ] All YAML files are syntactically valid
- [ ] All kustomizations build without errors
- [ ] ResourceSet selectors match ResourceSetInputProvider labels
- [ ] All template variables are defined in all environment inputs
- [ ] Git repository URL is correct in FluxInstance
- [ ] Git authentication secret will be created on target clusters
- [ ] Domain names are customized for your environment
- [ ] Passwords are changed from defaults (especially Grafana)
- [ ] Version numbers are appropriate
- [ ] Resource requests/limits are suitable for your cluster
- [ ] Storage sizes are adequate

## Continuous Validation

### Pre-commit Hook

Add a pre-commit hook to validate before committing:

```bash
cat > .git/hooks/pre-commit << 'EOF'
#!/bin/bash
echo "Running GitOps validation..."
python3 scripts/validate.py
if [ $? -ne 0 ]; then
    echo "Validation failed. Please fix errors before committing."
    exit 1
fi
echo "Validation passed!"
EOF

chmod +x .git/hooks/pre-commit
```

### CI/CD Pipeline

Add validation to your CI/CD pipeline:

```yaml
# Example GitHub Actions workflow
name: Validate GitOps

on: [push, pull_request]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.x'

      - name: Install dependencies
        run: pip install pyyaml

      - name: Run validation
        run: python3 scripts/validate.py
```

## Troubleshooting Validation Errors

### YAML Syntax Errors

```
Error: yaml.scanner.ScannerError: mapping values are not allowed here
```

**Solution:** Check for proper YAML indentation and syntax. Common issues:
- Missing spaces after colons
- Incorrect indentation
- Unquoted strings containing special characters

### Kustomization Build Errors

```
Error: accumulating resources: accumulation err='accumulating resources from '../../apps': ...
```

**Solution:** Check that:
- All referenced files exist
- Paths in kustomization.yaml are correct
- No circular dependencies exist

### Label Selector Mismatches

```
Error: No providers match ResourceSet 'cert-manager'
```

**Solution:** Ensure ResourceSetInputProvider labels match ResourceSet selectors:
- ResourceSet has `matchLabels: {app: cert-manager}`
- ResourceSetInputProvider has `labels: {app: cert-manager}`

### Missing Template Variables

```
Error: dev: Missing ['namespace', 'version']
```

**Solution:** Add missing variables to the ResourceSetInputProvider's `defaultValues` section.

## Performance Testing

### Resource Count by Environment

```bash
# Count total resources
for env in dev staging production; do
    count=$(./kubectl kustomize bootstrap/$env/ | grep -c '^kind:')
    echo "$env: $count resources"
done
```

### Expected Resource Counts

| Environment | Expected Resources |
|-------------|-------------------|
| Dev | ~26 resources |
| Staging | ~26 resources |
| Production | ~26 resources |

Breakdown per environment:
- 1 Namespace (flux-system)
- 1 FluxInstance
- 1 ConfigMap (cluster-config)
- 3 ResourceSets (cert-manager, external-dns, kube-prometheus-stack)
- 3 ResourceSetInputProviders (one per app)
- ~17 templated resources (HelmRepositories, HelmReleases, Namespaces)

## Next Steps

After validation passes:
1. Review BOOTSTRAP.md for deployment instructions
2. Customize environment values for your infrastructure
3. Set up Git authentication
4. Deploy to dev cluster first
5. Monitor and validate
6. Promote to staging, then production
