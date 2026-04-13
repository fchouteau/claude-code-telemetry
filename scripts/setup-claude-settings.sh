#!/usr/bin/env bash
set -euo pipefail

SETTINGS_FILE="${HOME}/.claude/settings.json"

DESIRED_ENV='{
  "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
  "OTEL_METRICS_EXPORTER": "otlp",
  "OTEL_LOGS_EXPORTER": "otlp",
  "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc",
  "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4317",
  "OTEL_METRIC_EXPORT_INTERVAL": "60000",
  "OTEL_LOGS_EXPORT_INTERVAL": "5000",
  "OTEL_LOG_TOOL_DETAILS": "1"
}'

# Check for jq
if ! command -v jq &>/dev/null; then
  echo "Error: jq is required but not installed. Install it with: sudo apt install jq" >&2
  exit 1
fi

# Ensure the settings file exists
if [[ ! -f "${SETTINGS_FILE}" ]]; then
  echo "Creating ${SETTINGS_FILE} with empty JSON object."
  mkdir -p "$(dirname "${SETTINGS_FILE}")"
  echo '{}' > "${SETTINGS_FILE}"
fi

# Read current settings
current="$(cat "${SETTINGS_FILE}")"

# Compute which keys are being added or changed
current_env="$(echo "${current}" | jq -r '.env // {}')"

echo "Merging telemetry env vars into ${SETTINGS_FILE}..."

added=()
skipped=()

while IFS="=" read -r key value; do
  existing="$(echo "${current_env}" | jq -r --arg k "${key}" '.[$k] // empty')"
  if [[ -z "${existing}" ]]; then
    added+=("  + ${key}=${value}")
  elif [[ "${existing}" != "${value}" ]]; then
    skipped+=("  = ${key} (keeping existing value: '${existing}')")
  fi
done < <(echo "${DESIRED_ENV}" | jq -r 'to_entries[] | "\(.key)=\(.value)"')

# Merge: desired env keys win only if not already present; preserve existing user env vars
# Strategy: start with desired env, then overlay existing env on top (existing keys take priority)
merged="$(
  echo "${current}" | jq \
    --argjson desired_env "${DESIRED_ENV}" \
    '
      # Merge env: desired keys as base, then existing env overlaid (existing wins)
      .env = ($desired_env + (.env // {}))
    '
)"

echo "${merged}" > "${SETTINGS_FILE}"

if [[ ${#added[@]} -eq 0 && ${#skipped[@]} -eq 0 ]]; then
  echo "No changes needed — settings are already up to date."
else
  if [[ ${#added[@]} -gt 0 ]]; then
    echo "Added:"
    printf '%s\n' "${added[@]}"
  fi
  if [[ ${#skipped[@]} -gt 0 ]]; then
    echo "Preserved (user-customized):"
    printf '%s\n' "${skipped[@]}"
  fi
fi

echo "Done. ${SETTINGS_FILE} updated."
