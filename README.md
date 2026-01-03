# GitOps Repository - Flux Operator with ResourceSets

This repository contains a multi-environment GitOps configuration using Flux Operator with ResourceSets and static ResourceSetProviders.

## Repository Structure

```
.
├── apps/
│   ├── cert-manager/
│   │   └── resourceset.yaml          # ResourceSet definition for cert-manager
│   ├── external-dns/
│   │   └── resourceset.yaml          # ResourceSet definition for external-dns
│   └── kube-prometheus-stack/
│       └── resourceset.yaml          # ResourceSet definition for kube-prometheus-stack
├── environments/
│   ├── dev/
│   │   ├── cert-manager-inputs.yaml
│   │   ├── external-dns-inputs.yaml
│   │   ├── kube-prometheus-stack-inputs.yaml
│   │   └── cluster-config.yaml       # ConfigMap for post-build substitution
│   ├── staging/
│   │   ├── cert-manager-inputs.yaml
│   │   ├── external-dns-inputs.yaml
│   │   ├── kube-prometheus-stack-inputs.yaml
│   │   └── cluster-config.yaml
│   └── production/
│       ├── cert-manager-inputs.yaml
│       ├── external-dns-inputs.yaml
│       ├── kube-prometheus-stack-inputs.yaml
│       └── cluster-config.yaml
└── README.md
```

## Architecture

### ResourceSets

Each application (cert-manager, external-dns, kube-prometheus-stack) has its own ResourceSet definition in the `apps/` directory. ResourceSets define the Helm releases and related resources using templating syntax `<< inputs.fieldname >>`.

### ResourceSetInputProviders

Each environment (dev, staging, production) has separate ResourceSetInputProvider files for each application. These providers use the `Static` type and contain environment-specific values such as:

- Chart versions
- Replica counts
- Resource limits
- Ingress hostnames
- Storage sizes
- Configuration parameters

### Post-Build Substitution

Each environment includes a `cluster-config.yaml` ConfigMap that can be used for post-build substitution via `postBuild.substituteFrom`. This allows injecting environment metadata without modifying the base templates.

## Prerequisites

1. Kubernetes cluster(s) (one per environment or multi-cluster setup)
2. Flux Operator installed on the cluster(s)
3. kubectl configured with access to your cluster(s)

## Installation

### 1. Install Flux Operator

Follow the official Flux Operator installation guide:
https://fluxoperator.dev/docs/getting-started/

```bash
# Example installation (check official docs for latest method)
kubectl apply -f https://github.com/controlplaneio-fluxcd/flux-operator/releases/latest/download/install.yaml
```

### 2. Deploy Application ResourceSets

Apply the ResourceSet definitions to your cluster:

```bash
# Apply all ResourceSet definitions
kubectl apply -f apps/cert-manager/resourceset.yaml
kubectl apply -f apps/external-dns/resourceset.yaml
kubectl apply -f apps/kube-prometheus-stack/resourceset.yaml
```

### 3. Deploy Environment Configuration

Choose the environment you want to deploy (dev, staging, or production):

```bash
# For dev environment
kubectl apply -f environments/dev/

# For staging environment
kubectl apply -f environments/staging/

# For production environment
kubectl apply -f environments/production/
```

## Customization

### Adding a New Application

1. Create a new directory under `apps/`:
   ```bash
   mkdir apps/my-app
   ```

2. Create a `resourceset.yaml` file with your Helm release definition:
   ```yaml
   apiVersion: fluxcd.controlplane.io/v1
   kind: ResourceSet
   metadata:
     name: my-app
     namespace: flux-system
   spec:
     inputsFrom:
       - matchLabels:
           app: my-app
     resources:
       # Your Helm release and other resources
   ```

3. Create ResourceSetInputProvider files for each environment:
   ```bash
   # environments/dev/my-app-inputs.yaml
   apiVersion: fluxcd.controlplane.io/v1
   kind: ResourceSetInputProvider
   metadata:
     name: my-app-dev
     namespace: flux-system
     labels:
       app: my-app
       environment: dev
   spec:
     type: Static
     defaultValues:
       # Your environment-specific values
   ```

### Modifying Environment Values

Edit the respective `*-inputs.yaml` files in the environment directories:

```bash
# Edit dev cert-manager configuration
vi environments/dev/cert-manager-inputs.yaml

# Edit production kube-prometheus-stack configuration
vi environments/production/kube-prometheus-stack-inputs.yaml
```

### Using Post-Build Substitution

The `cluster-config.yaml` ConfigMap in each environment can be used to inject additional variables. Values in this ConfigMap can be referenced in your HelmRelease values using `${variable_name}` syntax.

## Environment Differences

| Setting | Dev | Staging | Production |
|---------|-----|---------|------------|
| cert-manager replicas | 1 | 2 | 3 |
| cert-manager resources | 100m/128Mi | 200m/256Mi | 500m/512Mi |
| Prometheus replicas | retention | 7d | 15d | 30d |
| Prometheus storage | 10Gi | 50Gi | 100Gi |
| Domain | *.dev.example.com | *.staging.example.com | *.example.com |

## Monitoring Deployment

Check the status of your ResourceSets and HelmReleases:

```bash
# Check ResourceSets
kubectl get resourcesets -n flux-system

# Check ResourceSetInputProviders
kubectl get resourcesetinputproviders -n flux-system

# Check HelmReleases across namespaces
kubectl get helmreleases -A

# Check specific application
kubectl get helmrelease -n monitoring kube-prometheus-stack
```

## Troubleshooting

### ResourceSet not creating resources

1. Check if ResourceSetInputProvider exists and has correct labels:
   ```bash
   kubectl get resourcesetinputproviders -n flux-system --show-labels
   ```

2. Check ResourceSet status:
   ```bash
   kubectl describe resourceset <name> -n flux-system
   ```

### HelmRelease failing

Check the HelmRelease status and events:

```bash
kubectl describe helmrelease <name> -n <namespace>
```

### Template syntax errors

Ensure you're using the correct template syntax: `<< inputs.fieldname >>`

## Security Considerations

1. **Passwords**: Change default passwords in production (especially Grafana admin password)
2. **Secrets**: Consider using sealed-secrets or external-secrets-operator for sensitive data
3. **RBAC**: Implement proper RBAC policies for flux-system namespace
4. **Network Policies**: Add network policies to restrict pod-to-pod communication

## Additional Resources

- [Flux Operator Documentation](https://fluxoperator.dev/)
- [ResourceSet Definition Guide](https://fluxoperator.dev/docs/resourcesets/app-definition/)
- [Helm Controller Documentation](https://fluxcd.io/flux/components/helm/)
