#!/usr/bin/env python3
"""
Validation script for Flux Operator GitOps repository.
This script validates:
- YAML syntax
- Kustomization builds
- ResourceSet label selectors
- Template variable completeness
"""

import yaml
import subprocess
import sys
import re
from pathlib import Path

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'

def print_header(text):
    print(f"\n{Colors.BLUE}{'=' * 60}{Colors.RESET}")
    print(f"{Colors.BLUE}{text}{Colors.RESET}")
    print(f"{Colors.BLUE}{'=' * 60}{Colors.RESET}\n")

def print_success(text):
    print(f"{Colors.GREEN}✅ {text}{Colors.RESET}")

def print_error(text):
    print(f"{Colors.RED}❌ {text}{Colors.RESET}")

def print_warning(text):
    print(f"{Colors.YELLOW}⚠️  {text}{Colors.RESET}")

def validate_yaml_syntax():
    """Validate YAML syntax of all manifests"""
    print_header("1. Validating YAML Syntax")

    files = list(Path('apps').rglob('*.yaml'))
    files += list(Path('bootstrap').rglob('*.yaml'))
    files += list(Path('environments').rglob('*.yaml'))

    errors = []
    for file in files:
        try:
            with open(file, 'r') as f:
                list(yaml.safe_load_all(f))
            print(f"  ✓ {file}")
        except Exception as e:
            errors.append(f"{file}: {e}")
            print_error(f"{file}: {e}")

    if errors:
        print_error(f"YAML syntax validation failed: {len(errors)} error(s)")
        return False
    else:
        print_success("All YAML files are syntactically valid")
        return True

def validate_kustomizations():
    """Validate kustomization builds"""
    print_header("2. Validating Kustomization Builds")

    # Check if kubectl is available
    try:
        subprocess.run(['kubectl', 'version', '--client'],
                      capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print_warning("kubectl not found, downloading...")
        subprocess.run([
            'curl', '-LO',
            'https://dl.k8s.io/release/stable.txt'
        ], capture_output=True, check=True)
        with open('stable.txt', 'r') as f:
            version = f.read().strip()
        subprocess.run([
            'curl', '-LO',
            f'https://dl.k8s.io/release/{version}/bin/linux/amd64/kubectl'
        ], capture_output=True, check=True)
        subprocess.run(['chmod', '+x', './kubectl'], check=True)
        kubectl_cmd = './kubectl'
    else:
        kubectl_cmd = 'kubectl'

    kustomizations = [
        'bootstrap/dev',
        'bootstrap/staging',
        'bootstrap/production',
        'apps',
        'environments/dev',
        'environments/staging',
        'environments/production'
    ]

    errors = []
    for kust_path in kustomizations:
        try:
            result = subprocess.run(
                [kubectl_cmd, 'kustomize', kust_path],
                capture_output=True,
                check=True,
                text=True
            )
            resource_count = result.stdout.count('kind:')
            print(f"  ✓ {kust_path} ({resource_count} resources)")
        except subprocess.CalledProcessError as e:
            errors.append(f"{kust_path}: {e.stderr}")
            print_error(f"{kust_path}: Build failed")

    if errors:
        print_error(f"Kustomization validation failed: {len(errors)} error(s)")
        return False
    else:
        print_success("All kustomizations build successfully")
        return True

def extract_template_vars(obj):
    """Extract template variables from YAML object"""
    vars = set()
    if isinstance(obj, dict):
        for v in obj.values():
            vars.update(extract_template_vars(v))
    elif isinstance(obj, list):
        for item in obj:
            vars.update(extract_template_vars(item))
    elif isinstance(obj, str):
        matches = re.findall(r'<<\s*inputs\.(\w+)(?:\s*\|[^>]+)?\s*>>', obj)
        vars.update(matches)
    return vars

def validate_label_selectors():
    """Validate ResourceSet selectors match ResourceSetInputProvider labels"""
    print_header("3. Validating Label Selectors")

    # Load ResourceSets
    resourcesets = {}
    for app in ['cert-manager', 'external-dns', 'kube-prometheus-stack']:
        with open(f'apps/{app}/resourceset.yaml', 'r') as f:
            rs = yaml.safe_load(f)
            resourcesets[rs['metadata']['name']] = rs['spec']['inputsFrom'][0]['matchLabels']

    # Load ResourceSetInputProviders
    providers = {}
    for env in ['dev', 'staging', 'production']:
        for app in ['cert-manager', 'external-dns', 'kube-prometheus-stack']:
            with open(f'environments/{env}/{app}-inputs.yaml', 'r') as f:
                provider = yaml.safe_load(f)
                providers[provider['metadata']['name']] = provider['metadata']['labels']

    # Validate matching
    errors = []
    for rs_name, selector in resourcesets.items():
        matching = [
            name for name, labels in providers.items()
            if all(labels.get(k) == v for k, v in selector.items())
        ]
        print(f"  ResourceSet '{rs_name}':")
        print(f"    Selector: {selector}")
        print(f"    Matches: {len(matching)} provider(s) - {matching}")
        if len(matching) == 0:
            errors.append(f"No providers match ResourceSet '{rs_name}'")
            print_error(f"    No matching providers!")

    if errors:
        print_error("Label selector validation failed")
        return False
    else:
        print_success("All ResourceSets have matching providers")
        return True

def validate_template_variables():
    """Validate all template variables are defined in input providers"""
    print_header("4. Validating Template Variables")

    apps = {
        'cert-manager': {
            'resourceset': 'apps/cert-manager/resourceset.yaml',
            'inputs': [
                'environments/dev/cert-manager-inputs.yaml',
                'environments/staging/cert-manager-inputs.yaml',
                'environments/production/cert-manager-inputs.yaml'
            ]
        },
        'external-dns': {
            'resourceset': 'apps/external-dns/resourceset.yaml',
            'inputs': [
                'environments/dev/external-dns-inputs.yaml',
                'environments/staging/external-dns-inputs.yaml',
                'environments/production/external-dns-inputs.yaml'
            ]
        },
        'kube-prometheus-stack': {
            'resourceset': 'apps/kube-prometheus-stack/resourceset.yaml',
            'inputs': [
                'environments/dev/kube-prometheus-stack-inputs.yaml',
                'environments/staging/kube-prometheus-stack-inputs.yaml',
                'environments/production/kube-prometheus-stack-inputs.yaml'
            ]
        }
    }

    all_ok = True
    for app_name, files in apps.items():
        with open(files['resourceset'], 'r') as f:
            rs = yaml.safe_load(f)
            required_vars = extract_template_vars(rs['spec']['resources'])

        print(f"  App: {app_name}")
        print(f"    Required: {sorted(required_vars)}")

        for input_file in files['inputs']:
            env = input_file.split('/')[1]
            with open(input_file, 'r') as f:
                provider = yaml.safe_load(f)
                provided_vars = set(provider['spec']['defaultValues'].keys())

            missing = required_vars - provided_vars

            if missing:
                print_error(f"    {env}: Missing {sorted(missing)}")
                all_ok = False
            else:
                print(f"    ✓ {env}: All variables present")

    if all_ok:
        print_success("All template variables properly defined")
        return True
    else:
        print_error("Template variable validation failed")
        return False

def main():
    print(f"\n{Colors.BLUE}🔍 Flux Operator GitOps Repository Validation{Colors.RESET}")

    results = []
    results.append(("YAML Syntax", validate_yaml_syntax()))
    results.append(("Kustomization Builds", validate_kustomizations()))
    results.append(("Label Selectors", validate_label_selectors()))
    results.append(("Template Variables", validate_template_variables()))

    # Summary
    print_header("Validation Summary")
    for name, passed in results:
        if passed:
            print_success(f"{name}: PASSED")
        else:
            print_error(f"{name}: FAILED")

    passed_count = sum(1 for _, p in results if p)
    total_count = len(results)

    print(f"\n{Colors.BLUE}{'=' * 60}{Colors.RESET}")
    if passed_count == total_count:
        print_success(f"All {total_count} validation checks passed! ✨")
        print(f"\n{Colors.GREEN}The bootstrap configuration is ready to deploy!{Colors.RESET}\n")
        return 0
    else:
        print_error(f"{total_count - passed_count}/{total_count} validation checks failed")
        print(f"\n{Colors.RED}Please fix the errors before deploying.{Colors.RESET}\n")
        return 1

if __name__ == '__main__':
    sys.exit(main())
