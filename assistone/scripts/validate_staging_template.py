import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SECRET_PARAMS = (
    "DbPassword",
    "ServiceSigningKey",
    "TokenEncryptionKey",
    "OauthClientId",
    "OauthClientSecret",
    "CrmServiceSigningKey",
)

REQUIRED_RESOURCES = (
    "AssistOneVpc",
    "ApplicationLoadBalancer",
    "HttpsListener",
    "ApiService",
    "WorkerService",
    "AssistOneDatabase",
    "TranscriptBucket",
    "AppSecrets",
    "AssistOneKey",
    "AlarmTopic",
    "Api5xxAlarm",
    "DatabaseStorageAlarm",
    "EcsCpuAlarm",
)


def validate_template(path: Path) -> list[str]:
    errors: list[str] = []
    template = json.loads(path.read_text(encoding="utf-8"))
    parameters = template.get("Parameters", {})
    resources = template.get("Resources", {})

    if template.get("AWSTemplateFormatVersion") != "2010-09-09":
        errors.append("missing CloudFormation template version")
    if parameters.get("Environment", {}).get("AllowedValues") != ["staging"]:
        errors.append("Environment must be locked to staging")
    for name in SECRET_PARAMS:
        if not parameters.get(name, {}).get("NoEcho"):
            errors.append(f"parameter {name} must be NoEcho")
    for name in REQUIRED_RESOURCES:
        if name not in resources:
            errors.append(f"missing resource {name}")

    secret_template = resources.get("AppSecrets", {}).get("Properties", {}).get("SecretString", {}).get("Fn::Sub")
    if not isinstance(secret_template, list) or not isinstance(secret_template[0], str):
        errors.append("AppSecrets must build SecretString via Fn::Sub")
        return errors
    secret_keys = set(re.findall(r'"([A-Z0-9_]+)"\s*:', secret_template[0]))
    expected_keys = {
        "SERVICE_SIGNING_KEY",
        "TOKEN_ENCRYPTION_KEY",
        "OAUTH_CLIENT_ID",
        "OAUTH_CLIENT_SECRET",
        "CRM_SERVICE_URL",
        "CRM_SERVICE_SIGNING_KEY",
        "DATABASE_URL",
    }
    if secret_keys != expected_keys:
        errors.append(f"AppSecrets keys mismatch: {sorted(secret_keys ^ expected_keys)}")

    for task_name in ("ApiTaskDefinition", "WorkerTaskDefinition"):
        containers = resources.get(task_name, {}).get("Properties", {}).get("ContainerDefinitions", [])
        for container in containers:
            for secret in container.get("Secrets", []):
                value = secret.get("ValueFrom")
                if not isinstance(value, dict) or "Fn::Sub" not in value:
                    errors.append(f"{task_name} secret {secret.get('Name')} must use Fn::Sub")
                    continue
                expr = value["Fn::Sub"]
                ref = expr[0] if isinstance(expr, list) else expr
                match = re.search(r":([A-Z0-9_]+)::$", ref)
                if not match or match.group(1) not in expected_keys:
                    errors.append(f"{task_name} secret {secret.get('Name')} references unknown key")

    bucket = resources.get("TranscriptBucket", {}).get("Properties", {})
    if bucket.get("VersioningConfiguration", {}).get("Status") != "Enabled":
        errors.append("TranscriptBucket versioning must be enabled")
    if not bucket.get("PublicAccessBlockConfiguration", {}).get("BlockPublicPolicy"):
        errors.append("TranscriptBucket must block public policies")
    db = resources.get("AssistOneDatabase", {}).get("Properties", {})
    if db.get("PubliclyAccessible") is not False or db.get("StorageEncrypted") is not True:
        errors.append("AssistOneDatabase must be encrypted and private")
    return errors


def main() -> int:
    path = ROOT / "deploy" / "staging-cloudformation.json"
    errors = validate_template(path)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"OK: {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
